"""Group chats: one fwdsvc process (reticulum-group-chat) per group, one sub-folder each.

kulupulipu writes each group's config.toml from its group.cfg, starts the process,
watches it and reads its state files (members, bans, history, pins) for the web UI.

The groups reach Reticulum through a bridge in this process: a LocalServerInterface
on 127.0.0.1 (like the one rnsd opens for its programs). To Reticulum a group is then a
local program like NomadNet or Sideband: no TCPServerInterface and no transport needed
in the Reticulum config, with rnsd or with this server's own instance.

fwdsvc reads its state files at start and keeps them in memory, so what the web UI
changes there (kick, ban, roles, description, pins) is written while the group is
stopped: a running group stops for a moment and starts again.
"""
import collections
import datetime
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request

import RNS

from . import config, log

REPO = "thatSFguy/reticulum-group-chat"
PROJECT = "https://github.com/" + REPO
WINDOWS = sys.platform.startswith("win")
EXE = "fwdsvc.exe" if WINDOWS else "fwdsvc"
HEX32 = re.compile(r"^[0-9a-f]{32}$")
NICK = re.compile(r"^[A-Za-z0-9_-]{1,24}$")
# "fwdsvc 2026/11/29 16:52:11.113316 INFO  text" (+ "<6>" in front for the journal)
LINE = re.compile(r"^(?:<\d>)?fwdsvc \d{4}/\d\d/\d\d \d\d:\d\d:\d\d(?:\.\d+)? (DEBUG|INFO|WARN|ERROR)\s?(.*)$")
STAMP = re.compile(r"^(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d):(\d\d)(?:\.(\d+))?(Z|[+-]\d\d:\d\d)$")
# images, replies, quotes, reactions, comments, continuations (fwdsvc's default)
BASE_FIELDS = [6, 48, 49, 64, 65, 66]
FIELD_FILES, FIELD_AUDIO = 5, 7
STOP_SECONDS = 6
# seconds before starting again a group that died, after each failure in a row
BACKOFF = (10, 30, 60, 120, 300)
ZERO_TIME = "0001-01-01T00:00:00Z"
MAX_INFO = 256
MAX_PINS = 10
MAX_PIN = 200
MAX_DOWNLOAD = 60 * 1024 * 1024


def now_rfc3339():
    return datetime.datetime.now(datetime.timezone.utc).astimezone().isoformat()


def ts(s):
    """Go's RFC 3339 time (nanoseconds, zone) as epoch seconds; None for the zero time."""
    m = STAMP.match(str(s or ""))
    if not m or m.group(1) == "0001":
        return None
    y, mo, d, h, mi, se, frac, zone = m.groups()
    tz = datetime.timezone.utc
    if zone != "Z":
        sign = 1 if zone[0] == "+" else -1
        tz = datetime.timezone(sign * datetime.timedelta(hours=int(zone[1:3]), minutes=int(zone[4:6])))
    us = int((frac or "0")[:6].ljust(6, "0"))
    try:
        return datetime.datetime(int(y), int(mo), int(d), int(h), int(mi), int(se), us, tzinfo=tz).timestamp()
    except ValueError:
        return None


def tq(s):
    """A TOML basic string (JSON escapes are TOML escapes, DEL aside)."""
    return json.dumps(str(s), ensure_ascii=False).replace("\x7f", "\\u007f")


def hex_list(text, what):
    out = []
    for h in re.split(r"[\s,;]+", str(text or "").strip().lower()):
        if not h:
            continue
        if not HEX32.match(h):
            raise ValueError("%s: %s is not an LXMF address (32 hex characters)" % (what, h))
        if h not in out:
            out.append(h)
    return out


def asset_name():
    """Name of the fwdsvc release binary for this computer, None if there is none."""
    m = platform.machine().lower()
    arch = {"x86_64": "amd64", "amd64": "amd64", "aarch64": "arm64", "arm64": "arm64",
            "armv7l": "armv7", "armv7": "armv7", "armv8l": "armv7", "armv6l": "armv6"}.get(m)
    if WINDOWS:
        return "fwdsvc-windows-amd64.exe" if arch == "amd64" else None
    if sys.platform == "darwin":
        return "fwdsvc-darwin-arm64" if arch == "arm64" else None
    if sys.platform.startswith("linux") and arch:
        return "fwdsvc-linux-" + arch
    return None


def pid_alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except (OSError, ValueError):
        return False


class Bridge:
    """Where the groups plug into this server's Reticulum: 127.0.0.1:<port>."""

    def __init__(self):
        self.iface = None
        self.port = None
        self.error = ""

    def ensure(self, port):
        if self.iface:
            if port != self.port:
                log.line("Group bridge port changed to %d: it applies after a server restart, still on %d" % (port, self.port), kind="warn")
            return True
        try:
            from RNS.Interfaces import LocalInterface
            iface = LocalInterface.LocalServerInterface(RNS.Transport, bindport=port)
            iface.OUT = True
            RNS.Transport.add_interface(iface)
        except Exception as e:
            self.error = "Group bridge not started on 127.0.0.1:%d: %s (port in use? change Group bridge port in Settings)" % (port, e)
            log.line(self.error, kind="error")
            return False
        self.iface, self.port, self.error = iface, port, ""
        log.line("Group bridge on 127.0.0.1:%d: the groups join Reticulum here" % port)
        return True

    def info(self):
        return {"up": bool(self.iface), "port": self.port, "error": self.error,
                "clients": getattr(self.iface, "clients", 0) if self.iface else 0}


class Group:
    def __init__(self, mgr, folder):
        self.mgr = mgr
        self.folder = folder
        self.id = os.path.basename(folder)
        self.tag = "group:" + self.id
        self.cfg = config.Config(os.path.join(folder, "group.cfg"), config.GROUP_DEFAULTS)
        self.lock = threading.RLock()
        self.proc = None
        self.state = "stopped"
        self.error = ""
        self.warning = ""
        self.started = None
        self.wanted = False
        self.unhealthy = ""
        self.fails = 0
        self.retry_at = None
        self.tail = collections.deque(maxlen=30)
        self.version = ""
        self.address = self.read_address()

    # ---- files ----

    def path(self, name):
        return os.path.join(self.folder, name)

    @property
    def name(self):
        return self.cfg.get("group", "name")

    def read_address(self):
        try:
            ident = RNS.Identity.from_file(self.path("identity"))
            return RNS.hexrep(RNS.Destination.hash_from_name_and_identity("lxmf.delivery", ident), delimit=False)
        except Exception:
            return ""

    def read_json(self, name, default):
        try:
            with open(self.path(name), encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, type(default)) else default
        except (OSError, ValueError):
            return default

    def write_json(self, name, data):
        tmp = self.path(name + ".nstmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        os.replace(tmp, self.path(name))

    def log(self, text, kind="info"):
        log.line(text, node=self.tag, kind=kind)

    # ---- config.toml ----

    def toml(self):
        c = self.cfg
        g = lambda k: c.get("group", k).strip()
        on = lambda k: c.getbool("group", k)

        def n(key, label, lo=0, hi=None):
            try:
                v = int(g(key) or config.GROUP_DEFAULTS["group"][key])
            except ValueError:
                raise ValueError("%s: not a number" % label)
            if v < lo or (hi is not None and v > hi):
                raise ValueError("%s: %s" % (label, ("%d to %d" % (lo, hi)) if hi is not None else ("at least %d" % lo)))
            return v

        name = " ".join(g("name").split())
        if not name:
            raise ValueError("the group has no name")
        admins = hex_list(g("admins"), "Admins")
        mods = [h for h in hex_list(g("mods"), "Mods") if h not in admins]
        if g("interfaces"):
            addrs = []
            for a in re.split(r"[\s,;]+", g("interfaces")):
                if not a:
                    continue
                host, _, port = a.rpartition(":")
                if not host or not port.isdigit() or not 0 < int(port) < 65536:
                    raise ValueError("Reticulum connection: %s is not host:port" % a)
                addrs.append(a)
        else:
            addrs = ["127.0.0.1:%d" % self.mgr.bridge_port()]
        stamp = n("inbound_stamp_cost", "Stamp cost", 0, 254)
        if on("enforce_inbound_stamps") and not stamp:
            raise ValueError("Enforce stamps needs a stamp cost above 0")
        mode = g("propagation_mode") or "fallback"
        if mode not in ("fallback", "always"):
            raise ValueError("Propagation mode: fallback or always")
        node = g("propagation_node").lower()
        if node and not HEX32.match(node):
            raise ValueError("Propagation node: not a destination hash (32 hex characters)")
        level = g("log_level") or "info"
        if level not in ("debug", "info", "warn", "error"):
            raise ValueError("Log level: debug, info, warn or error")
        fields = sorted(set(BASE_FIELDS + ([FIELD_FILES] if on("allow_files") else []) + ([FIELD_AUDIO] if on("allow_audio") else [])))
        L = [
            "# Written by kulupulipu at every start of this group from group.cfg:",
            "# change the settings in the web UI or in group.cfg, not here.",
            "admins = [%s]" % ", ".join(tq(h) for h in admins),
            "mods = [%s]" % ", ".join(tq(h) for h in mods),
            "",
            "[service]",
            "display_name = %s" % tq(name),
            "identity_path = %s" % tq(os.path.abspath(self.path("identity"))),
            "state_path = %s" % tq(os.path.abspath(self.path("state.json"))),
            "history_path = %s" % tq(os.path.abspath(self.path("history.json"))),
            "log_level = %s" % tq(level),
            "locked = %s" % ("true" if on("locked") else "false"),
            "max_members = %d" % n("max_members", "Max members"),
            "max_inbound_chars = %d" % n("max_inbound_chars", "Longest message"),
            'announce_interval = "%dm"' % n("announce_interval", "Announce every", 1),
            'prune_after = "%dd"' % n("prune_after_days", "Remove inactive members after", 1),
            'prune_silent_after = "%dd"' % n("prune_silent_days", "Remove silent members after"),
            "forward_attachments = %s" % ("true" if on("forward_attachments") else "false"),
            "max_attachment_bytes = %d" % (n("max_attachment_kb", "Largest attachment") * 1024),
            "forwarded_fields = [%s]" % ", ".join(str(f) for f in fields),
            "inbound_stamp_cost = %d" % stamp,
            "enforce_inbound_stamps = %s" % ("true" if on("enforce_inbound_stamps") else "false"),
            "",
        ]
        for a in addrs:
            L += ["[[interfaces]]", 'type = "tcp_client"', "addr = %s" % tq(a), 'timeout = "10s"', ""]
        L += ["[replay]", "count = %d" % n("replay_count", "Messages replayed"),
              'max_age = "%dd"' % n("replay_days", "Replay messages up to"),
              "pins_on_join = %s" % ("true" if on("pins_on_join") else "false"), "",
              "[propagation]", "enabled = %s" % ("true" if on("propagation") else "false"), "mode = %s" % tq(mode)]
        if node:
            L.append("node = %s" % tq(node))
        return "\n".join(L) + "\n"

    def write_toml(self):
        text = self.toml()
        tmp = self.path("config.toml.tmp")
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        os.replace(tmp, self.path("config.toml"))

    # ---- process ----

    def running(self):
        return self.proc is not None and self.proc.poll() is None

    def start(self, retry=False):
        with self.lock:
            if self.running():
                return
            self.cfg.reload()
            self.wanted = True
            self.retry_at = None
            self.warning = self.unhealthy = ""
            if not retry:
                # a retry keeps showing why the last run failed until it is up
                self.error = ""
            binary = self.mgr.binary()
            if not binary:
                configured = self.mgr.cfg.get("groups", "binary").strip()
                return self.fail(("fwdsvc not found at %s (Settings, fwdsvc program)" % configured) if configured else
                                 "fwdsvc not found: install it with Install fwdsvc above, or set its path in Settings")
            if not os.path.isfile(self.path("identity")):
                return self.fail("no identity file in %s" % self.folder)
            try:
                self.write_toml()
            except ValueError as e:
                return self.fail("Settings: %s" % e)
            if not self.cfg.get("group", "interfaces").strip() and not self.mgr.ensure_bridge():
                return self.fail(self.mgr.bridge.error)
            self.reap_orphan()
            env = dict(os.environ)
            env.pop("JOURNAL_STREAM", None)     # plain lines, not journal ones
            kw = {"creationflags": subprocess.CREATE_NO_WINDOW} if WINDOWS else {"start_new_session": True}
            try:
                self.proc = subprocess.Popen([binary, "-config", os.path.abspath(self.path("config.toml"))],
                                             cwd=self.folder, env=env, stdin=subprocess.DEVNULL,
                                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **kw)
            except OSError as e:
                return self.fail("fwdsvc did not start: %s" % e)
            self.state = "starting"
            self.started = time.time()
            self.tail.clear()
            threading.Thread(target=self.read, args=(self.proc,), daemon=True).start()
            self.log("Starting fwdsvc (pid %d)" % self.proc.pid)

    def fail(self, why):
        self.state, self.error, self.wanted = "error", why, False
        self.log("Not started: %s" % why, "error")

    def read(self, proc):
        """fwdsvc's output into the server log, and what it tells about its health."""
        for raw in iter(proc.stdout.readline, b""):
            text = raw.decode("utf-8", "replace").rstrip()
            if not text:
                continue
            m = LINE.match(text)
            level, msg = (m.group(1), m.group(2).strip()) if m else ("INFO", text)
            self.tail.append((level, msg))
            current = proc is self.proc
            kind = {"WARN": "warn", "ERROR": "error"}.get(level, "info")
            if msg.startswith(("cmd from=", "new sender contact")):
                kind = "connect"
            elif msg.startswith(("announce verified", "on-demand /announce")):
                kind = "announce"
            if msg.startswith("delivery destination"):
                addr = msg.split(":", 1)[-1].strip()
                if HEX32.match(addr) and current:
                    self.address = addr
            if msg.startswith("outbound queue depth") and current:
                # the last line of the start banner; "no interfaces" would follow at once
                threading.Timer(2, self.up, args=(proc,)).start()
            if level == "ERROR" and msg.startswith("interface tcp_client") and current:
                self.warning = "Reticulum connection failed: %s" % msg[len("interface tcp_client"):].strip()
            if "no interfaces" in msg and current:
                self.unhealthy = "no Reticulum connection (%s)" % (self.warning or msg)
            m2 = re.match(r"fwdsvc (\S+) starting", msg)
            if m2 and current:
                self.version = m2.group(1)
            debug = self.cfg.get("group", "log_level") == "debug"
            # every announce heard on the mesh (about 30 lines a minute on a busy network):
            # only at log level debug, or they push everything else out of the log
            noise = msg.startswith("announce verified") or (msg.startswith("(announce") and "suppressed" in msg)
            if debug or (level != "DEBUG" and not noise):
                self.log(msg, kind)

    def up(self, proc):
        with self.lock:
            if proc is self.proc and proc.poll() is None and not self.unhealthy and self.state == "starting":
                self.state = "running"
                self.error = ""

    def last_error(self):
        for level, msg in reversed(self.tail):
            if level == "ERROR" or msg.startswith("ERROR"):
                return msg
        return self.tail[-1][1] if self.tail else ""

    def kill(self, proc):
        if proc.poll() is not None:
            return
        try:
            proc.terminate()
            proc.wait(STOP_SECONDS)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(STOP_SECONDS)
        except OSError:
            pass

    def stop(self, quiet=False):
        with self.lock:
            self.wanted = False
            self.retry_at = None
            proc, self.proc = self.proc, None
            if proc is not None and proc.poll() is None:
                self.kill(proc)
                if not quiet:
                    self.log("Stopped")
            self.state = "stopped"
            self.error = self.warning = self.unhealthy = ""
            self.started = None
            self.clean_tmp()

    def restart(self):
        with self.lock:
            self.stop(quiet=True)
            self.start()

    def announce(self):
        """Announce this group's LXMF delivery destination on the shared Reticulum.

        fwdsvc announces on its own interval, but the Reticulum announce cache
        forgets peers after a while; a manual announce helps after long silence
        or after rnsd/bridge reconnects. Uses the group's identity and the same
        app_data as fwdsvc (display name + inbound stamp cost).
        """
        self.cfg.reload()
        identity_path = self.path("identity")
        if not os.path.isfile(identity_path):
            raise ValueError("no identity file in %s" % self.folder)
        identity = RNS.Identity.from_file(identity_path)
        if identity is None:
            raise ValueError("identity could not be loaded")
        cost = self.cfg.getint("group", "inbound_stamp_cost")
        stamp = int(cost) if cost and int(cost) > 0 else None
        app_data = RNS.vendor.umsgpack.packb([self.name.encode("utf-8"), stamp])
        dest = RNS.Destination(identity, RNS.Destination.IN, RNS.Destination.SINGLE, "lxmf", "delivery")
        try:
            dest.announce(app_data=app_data)
        finally:
            try:
                RNS.Transport.deregister_destination(dest)
            except Exception:
                pass
        self.log("Announced as \"%s\" from the web UI" % self.name, "announce")
        return True

    def clean_tmp(self):
        # fwdsvc can leave .tmp-* files of its atomic writes when stopped
        try:
            for f in os.listdir(self.folder):
                if f.startswith(".tmp-"):
                    os.remove(self.path(f))
        except OSError:
            pass

    def reap_orphan(self):
        """A fwdsvc left running on this group's files (the server was killed): stopped first,
        or the new one would refuse to start."""
        if WINDOWS:
            # no instance lock there, and os.kill(pid, 0) would end the process
            return
        try:
            with open(self.path("state.json.lock")) as f:
                pid = int(f.read().strip() or 0)
        except (OSError, ValueError):
            return
        if not pid or pid == os.getpid() or not pid_alive(pid):
            return
        try:
            with open("/proc/%d/cmdline" % pid, "rb") as f:
                cmd = f.read().decode("utf-8", "replace")
        except OSError:
            return      # no /proc: cannot tell whose it is, leave it
        if "fwdsvc" not in cmd or os.path.abspath(self.path("config.toml")) not in cmd:
            return
        self.log("fwdsvc left running from before (pid %d): stopping it" % pid, "warn")
        try:
            os.kill(pid, 15)
            for _ in range(STOP_SECONDS * 10):
                if not pid_alive(pid):
                    break
                time.sleep(0.1)
            else:
                os.kill(pid, 9)
        except OSError:
            pass

    def job(self, now):
        with self.lock:
            proc = self.proc
            if proc is not None and proc.poll() is not None:
                self.proc = None
                code = proc.returncode
                why = self.last_error() or "no output"
                if code == 2:
                    # config refused: starting again changes nothing
                    self.fail("fwdsvc refused the settings: %s" % why)
                elif self.wanted:
                    self.retry_in(now, "fwdsvc exited (code %s): %s" % (code, why))
                else:
                    self.state = "stopped"
            elif proc is not None and self.unhealthy and self.wanted:
                # alive but deaf: without a Reticulum interface fwdsvc never tries again by itself
                self.proc = None
                self.kill(proc)
                self.retry_in(now, self.unhealthy)
            elif proc is None and self.wanted and self.retry_at and now >= self.retry_at:
                self.start(retry=True)
            elif proc is not None and self.state == "starting" and self.started and now - self.started > 20:
                # with log_level warn or error the start banner is not printed: alive is up
                self.up(proc)
            elif proc is not None and self.state == "running" and self.fails and self.started and now - self.started > 120:
                self.fails = 0

    def retry_in(self, now, why):
        delay = BACKOFF[min(self.fails, len(BACKOFF) - 1)]
        self.fails += 1
        self.retry_at = now + delay
        self.state = "error"
        self.error = "%s. Trying again in %ds" % (why, delay)
        self.unhealthy = ""
        self.log(self.error, "error")

    # ---- state files ----

    def roster(self):
        st = self.read_json("state.json", {})
        users = st.get("users") if isinstance(st.get("users"), dict) else {}
        banlist = [b for b in (st.get("banlist") or []) if isinstance(b, str)]
        return users, banlist

    def members(self):
        users, banlist = self.roster()
        try:
            admins = set(hex_list(self.cfg.get("group", "admins"), "admins"))
            mods = set(hex_list(self.cfg.get("group", "mods"), "mods"))
        except ValueError:
            admins, mods = set(), set()
        rows = []
        for h, u in users.items():
            if not isinstance(u, dict):
                continue
            seen = [t for t in (ts(u.get(k)) for k in ("joined_at", "last_message_at", "last_announce_at", "last_command_at")) if t]
            role = u.get("role") or ""
            cfg_role = "admin" if h in admins else "mod" if h in mods else ""
            rank = {"": 0, "mod": 1, "admin": 2}
            rows.append({"hash": h, "nick": u.get("nickname") or "", "joined": ts(u.get("joined_at")),
                         "last_message": ts(u.get("last_message_at")), "last_seen": max(seen) if seen else None,
                         "role": max(role, cfg_role, key=lambda r: rank.get(r, 0)), "cfg_role": cfg_role,
                         "paused": bool(u.get("paused")), "text_only": bool(u.get("text_only")),
                         "invited": bool(u.get("invited"))})
        rows.sort(key=lambda r: -(r["last_seen"] or 0))
        return {"members": rows, "banned": banlist}

    def history(self, limit=50):
        msgs = self.read_json("history.json", {}).get("messages") or []
        out = [{"at": ts(m.get("at")), "hash": m.get("sender_hash", ""), "nick": m.get("sender_nick", ""),
                "text": str(m.get("content", ""))} for m in msgs[-limit:] if isinstance(m, dict)]
        return list(reversed(out))

    def groupinfo(self):
        gi = self.read_json("groupinfo.json", {})
        pins = [{"at": ts(p.get("at")), "by": p.get("by", ""), "by_nick": p.get("by_nick", ""), "text": p.get("text", "")}
                for p in (gi.get("pins") or []) if isinstance(p, dict)]
        return {"info": gi.get("info") or "", "pins": pins}

    def counts(self):
        users, banlist = self.roster()
        msgs = self.read_json("history.json", {}).get("messages") or []
        queue = self.read_json("outbound.json", {}).get("messages") or []
        gi = self.read_json("groupinfo.json", {})
        last = ts(msgs[-1].get("at")) if msgs and isinstance(msgs[-1], dict) else None
        day = time.time() - 86400
        return {"members": len(users), "banned": len(banlist), "history": len(msgs), "last_message": last,
                "today": sum(1 for m in msgs if isinstance(m, dict) and (ts(m.get("at")) or 0) > day),
                "queue": len(queue), "pins": len(gi.get("pins") or []), "info": gi.get("info") or "",
                "paused": sum(1 for u in users.values() if isinstance(u, dict) and u.get("paused"))}

    def edit(self, what, fn):
        """Changes fwdsvc's files: only while it is stopped (it keeps them in memory and
        writes them back), so a running group stops and starts again around it."""
        with self.lock:
            was = self.running() or self.state == "starting"
            if was:
                self.stop(quiet=True)
            try:
                out = fn()
                self.log("%s (from the web UI)%s" % (what, ", group restarted" if was else ""))
                return out
            finally:
                if was:
                    self.start()

    def edit_roster(self, fn):
        def go():
            st = self.read_json("state.json", {})
            if not isinstance(st.get("users"), dict):
                st["users"] = {}
            if not isinstance(st.get("banlist"), list):
                st["banlist"] = []
            fn(st["users"], st["banlist"])
            self.write_json("state.json", st)
        return go

    @staticmethod
    def check_hash(h):
        h = str(h or "").strip().lower()
        if not HEX32.match(h):
            raise ValueError("not an LXMF address (32 hex characters)")
        return h

    def member_action(self, act, who, value=""):
        who = self.check_hash(who)

        def change(users, banlist):
            if act == "kick":
                if who not in users:
                    raise ValueError("not a member")
                users.pop(who)
            elif act == "ban":
                users.pop(who, None)
                if who not in banlist:
                    banlist.append(who)
            elif act == "unban":
                if who not in banlist:
                    raise ValueError("not banned")
                banlist.remove(who)
            elif act == "add":
                if who in banlist:
                    raise ValueError("banned: unban first")
                if who in users:
                    raise ValueError("already a member")
                nick = str(value or "").strip()
                if nick and not NICK.match(nick):
                    raise ValueError("nickname: 1-24 letters, digits, - or _")
                users[who] = {"nickname": nick or who[:8], "joined_at": now_rfc3339(), "last_announce_at": ZERO_TIME,
                              "last_message_at": ZERO_TIME, "last_command_at": ZERO_TIME, "invited": True}
            elif act == "role":
                # the role goes into the settings (admins / mods), like typing the address there:
                # /admin and /mods list only those, and they stay when the person leaves and
                # comes back. A role given in the chat (/usermode) is dropped: one source only.
                if who not in users:
                    raise ValueError("not a member")
                users[who].pop("role", None)
            elif act == "nick":
                if who not in users:
                    raise ValueError("not a member")
                if not NICK.match(str(value or "")):
                    raise ValueError("nickname: 1-24 letters, digits, - or _")
                users[who]["nickname"] = value
            elif act == "resume":
                if who not in users:
                    raise ValueError("not a member")
                users[who].pop("paused", None)
            else:
                raise KeyError("unknown action")

        text = {"kick": "Removed member %s", "ban": "Banned %s", "unban": "Unbanned %s", "add": "Added member %s",
                "role": "Role of %s set to " + (value or "user"), "nick": "Nickname of %s set to " + str(value),
                "resume": "Resumed %s"}.get(act, act + " %s")
        if act == "role":
            role = {"": "user"}.get(value, value)
            if role not in ("user", "mod", "admin"):
                raise ValueError("role: user, mod or admin")
            admins = [h for h in hex_list(self.cfg.get("group", "admins"), "Admins") if h != who]
            mods = [h for h in hex_list(self.cfg.get("group", "mods"), "Mods") if h != who]
            if role == "admin":
                admins.append(who)
            elif role == "mod":
                mods.append(who)
            roster = self.edit_roster(change)

            def go():
                roster()
                self.cfg.set({"group": {"admins": ", ".join(admins), "mods": ", ".join(mods)}})
            return self.edit("Role of %s set to %s" % (who, role), go)
        if act in ("kick", "ban"):
            # fwdsvc makes everyone in admins / mods a member again at every start:
            # a removed or banned admin would be back after the restart around this edit
            admins = [h for h in hex_list(self.cfg.get("group", "admins"), "Admins") if h != who]
            mods = [h for h in hex_list(self.cfg.get("group", "mods"), "Mods") if h != who]
            roster = self.edit_roster(change)

            def go():
                roster()
                self.cfg.set({"group": {"admins": ", ".join(admins), "mods": ", ".join(mods)}})
            return self.edit(text % who, go)
        self.edit(text % who, self.edit_roster(change))

    def set_info(self, text):
        text = " ".join(str(text or "").split())
        if len(text.encode("utf-8")) > MAX_INFO:
            raise ValueError("the description is longer than %d bytes" % MAX_INFO)

        def go():
            gi = self.read_json("groupinfo.json", {})
            gi["info"] = text
            gi.setdefault("pins", [])
            self.write_json("groupinfo.json", gi)
        self.edit("Description changed", go)

    def pin(self, text=None, remove=None):
        def go():
            gi = self.read_json("groupinfo.json", {})
            pins = [p for p in (gi.get("pins") or []) if isinstance(p, dict)]
            if remove is not None:
                i = int(remove)
                if not 0 <= i < len(pins):
                    raise ValueError("no such pin")
                pins.pop(i)
            else:
                t = " ".join(str(text or "").split())
                if not t:
                    raise ValueError("the pin is empty")
                if len(t.encode("utf-8")) > MAX_PIN:
                    raise ValueError("a pin is %d bytes at most" % MAX_PIN)
                if len(pins) >= MAX_PINS:
                    raise ValueError("%d pins at most: unpin one first" % MAX_PINS)
                pins.append({"at": now_rfc3339(), "by": "", "by_nick": "operator", "text": t})
            gi["pins"] = pins
            gi.setdefault("info", "")
            self.write_json("groupinfo.json", gi)
        self.edit("Pin removed" if remove is not None else "Message pinned", go)

    def clear_history(self):
        self.edit("History cleared", lambda: self.write_json("history.json", {"messages": []}))

    def info(self):
        c = self.counts()
        proc = self.proc
        return {"id": self.id, "name": self.name, "address": self.address, "state": self.state, "error": self.error,
                "warning": self.warning, "started": self.started, "pid": proc.pid if proc and proc.poll() is None else None,
                "version": self.version, "retry_at": self.retry_at, "locked": self.cfg.getbool("group", "locked"),
                "bridge": not self.cfg.get("group", "interfaces").strip(), "settings": self.cfg.as_dict(),
                "folder": self.folder, **c}


class Groups:
    def __init__(self, server):
        self.server = server
        self.items = {}
        self.bridge = Bridge()
        self.lock = threading.Lock()
        self._version = {}
        self.installing = False

    @property
    def cfg(self):
        return self.server.cfg

    @property
    def dir(self):
        d = self.cfg.get("groups", "groups_dir") or "groups"
        return d if os.path.isabs(d) else os.path.join(self.server.base, d)

    @property
    def trash_dir(self):
        return os.path.join(self.dir, ".trash")

    def bridge_port(self):
        return self.bridge.port or self.cfg.getint("groups", "bridge_port")

    def ensure_bridge(self):
        return self.bridge.ensure(self.cfg.getint("groups", "bridge_port"))

    # ---- fwdsvc binary ----

    def candidates(self):
        here = os.path.dirname(os.path.abspath(sys.argv[0] or "."))
        out = [os.path.join(self.server.base, "bin", EXE), os.path.join(here, "bin", EXE)]
        found = shutil.which("fwdsvc")
        if found:
            out.append(found)
        return out

    def binary(self):
        p = self.cfg.get("groups", "binary").strip()
        if p:
            p = os.path.expanduser(p)
            p = p if os.path.isabs(p) else os.path.join(self.server.base, p)
            return p if os.path.isfile(p) else None
        for c in self.candidates():
            if os.path.isfile(c) and (WINDOWS or os.access(c, os.X_OK)):
                return c
        return None

    def version_of(self, path):
        try:
            key = (path, os.path.getmtime(path))
        except OSError:
            return ""
        if key not in self._version:
            try:
                kw = {"creationflags": subprocess.CREATE_NO_WINDOW} if WINDOWS else {}
                r = subprocess.run([path, "-version"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=10, **kw)
                m = re.search(r"fwdsvc\s+(\S+)", r.stdout.decode("utf-8", "replace"))
                self._version[key] = m.group(1) if m else "?"
            except (OSError, subprocess.SubprocessError):
                self._version[key] = ""
        return self._version[key]

    def binary_info(self):
        p = self.binary()
        configured = self.cfg.get("groups", "binary").strip()
        return {"path": p or "", "version": self.version_of(p) if p else "", "configured": configured,
                "missing": bool(configured and not p), "asset": asset_name() or "", "installing": self.installing,
                "install_dir": os.path.join(self.server.base, "bin"), "project": PROJECT}

    def install(self):
        """The latest fwdsvc release for this computer into <base>/bin, checked against its SHA256SUMS."""
        asset = asset_name()
        if not asset:
            raise ValueError("no fwdsvc build for %s %s: build it from %s (go build ./cmd/fwdsvc) and set its path"
                             % (sys.platform, platform.machine(), PROJECT))
        if self.installing:
            raise ValueError("already downloading")
        self.installing = True
        try:
            def get(url, limit):
                req = urllib.request.Request(url, headers={"User-Agent": "kulupulipu", "Accept": "application/vnd.github+json"})
                with urllib.request.urlopen(req, timeout=60) as r:
                    data = r.read(limit + 1)
                if len(data) > limit:
                    raise ValueError("download too big")
                return data
            rel = json.loads(get("https://api.github.com/repos/%s/releases/latest" % REPO, 1_000_000))
            assets = {a.get("name"): a.get("browser_download_url") for a in rel.get("assets", [])}
            if asset not in assets or "SHA256SUMS" not in assets:
                raise ValueError("release %s has no %s" % (rel.get("tag_name"), asset))
            sums = get(assets["SHA256SUMS"], 100_000).decode("utf-8", "replace")
            want = next((ln.split()[0].lower() for ln in sums.splitlines() if ln.split()[-1:] == [asset]), "")
            data = get(assets[asset], MAX_DOWNLOAD)
            if not want or hashlib.sha256(data).hexdigest() != want:
                raise ValueError("checksum mismatch: download refused")
            dest_dir = os.path.join(self.server.base, "bin")
            os.makedirs(dest_dir, exist_ok=True)
            dest = os.path.join(dest_dir, EXE)
            tmp = dest + ".download"
            with open(tmp, "wb") as f:
                f.write(data)
            os.chmod(tmp, 0o755)
            try:
                os.replace(tmp, dest)
            except OSError as e:
                os.remove(tmp)
                raise ValueError("cannot replace %s (stop the groups first): %s" % (dest, e))
            log.line("fwdsvc %s installed in %s (sha256 checked)" % (rel.get("tag_name"), dest))
            return {"version": rel.get("tag_name"), "path": dest}
        finally:
            self.installing = False

    # ---- groups ----

    def load(self):
        os.makedirs(self.dir, exist_ok=True)
        for name in sorted(os.listdir(self.dir)):
            folder = os.path.join(self.dir, name)
            if name.startswith(".") or not os.path.isfile(os.path.join(folder, "group.cfg")):
                continue
            g = Group(self, folder)
            self.items[g.id] = g
            if g.cfg.getbool("group", "enabled"):
                g.start()

    def free_folder(self, name):
        slug = re.sub(r"[^a-z0-9]+", "-", str(name).lower()).strip("-") or "group"
        folder, n = os.path.join(self.dir, slug), 2
        while os.path.exists(folder):
            folder = os.path.join(self.dir, "%s-%d" % (slug, n))
            n += 1
        return folder

    def new(self, name):
        name = " ".join(str(name).split())[:60]
        if not name:
            raise ValueError("the name is empty")
        with self.lock:
            folder = self.free_folder(name)
            os.makedirs(folder)
        try:
            os.chmod(folder, 0o700)
        except OSError:
            pass
        with open(os.path.join(folder, "group.cfg"), "w", encoding="utf-8", newline="\n") as f:
            f.write(config.GROUP_TEMPLATE.format(name=name))
        ident = os.path.join(folder, "identity")
        RNS.Identity().to_file(ident)
        try:
            os.chmod(ident, 0o600)
        except OSError:
            pass
        g = Group(self, folder)
        self.items[g.id] = g
        log.line("Group %s created in %s, address %s: press Start to put it online" % (g.id, folder, g.address))
        return g

    def delete(self, gid):
        g = self.items.pop(gid)
        g.stop()
        os.makedirs(self.trash_dir, exist_ok=True)
        dest = os.path.join(self.trash_dir, "%s-%s" % (gid, time.strftime("%Y%m%d-%H%M%S")))
        shutil.move(g.folder, dest)
        log.line("Group %s moved to %s" % (gid, dest))

    def job(self, now):
        for g in list(self.items.values()):
            try:
                g.job(now)
            except Exception as e:
                log.line("Job error: %s" % e, node=g.tag, kind="error")

    def stop_all(self):
        threads = [threading.Thread(target=g.stop) for g in self.items.values() if g.running()]
        for t in threads:
            t.start()
        for t in threads:
            t.join(STOP_SECONDS * 2 + 2)

    def overview(self):
        return {"groups": [g.info() for g in self.items.values()], "bridge": self.bridge.info(),
                "bridge_port": self.cfg.getint("groups", "bridge_port"), "dir": self.dir}
