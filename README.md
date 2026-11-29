# kulupulipu

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="kserver/web/splash-dark.svg">
  <img src="kserver/web/splash-light.svg" alt="kulupulipu" width="420">
</picture>

[NomadNet](https://github.com/markqvist/NomadNet) nodes and LXMF group chats in one process, with a web UI to watch and manage them.

kulupulipu is based on [nomad-server](https://github.com/fr33n0w/nomad-server) by fr33n0w (version 0.1.4) and adds group chats with [reticulum-group-chat](https://github.com/thatSFguy/reticulum-group-chat). It has its own name, command, data folder (`~/.kulupulipu`) and port (8485), so it runs next to nomad-server. Don't run the same node in both: one identity must be online only once. *kulupulipu* is toki pona: *kulupu* (group, community) + *lipu* (page, document).

[![License](https://img.shields.io/badge/license-Reticulum%20License-blue.svg)](LICENSE)

![Overview](docs/overview.png)

## Features

- **Many nodes, one process**: each node has its own folder, identity, pages, files and counters
- **Serves like NomadNet**: `.mu` pages, executable pages, `.allowed` lists, `/file/` downloads, inline images
- **Web UI**: overview, stats per hour and day, live log, settings, page editor, light and dark theme
- **Counters**: every request and every byte, `{{visits}}` placeholders in the pages, probable crawlers marked
- **Visitors**: who is connected, who identified, block a peer or a single link, blackhole an identity in Reticulum
- **Plugins**: dynamic pages in Python inside the server (guestbooks, forms, live data), also on Windows
- **Backup**: one zip per node, identity export and import, removed nodes kept in a trash
- **Group chats**: LXMF groups (reticulum-group-chat) started, watched and managed from the Groups tab
- **Honeypot nodes** (advanced): bait pages and hidden traps that catch crawlers
- Runs on Windows, Linux, macOS, Raspberry Pi and Docker; only needs `rns`

## Quick start

```
cd kulupulipu
pip install rns
python kulupulipu.py
```

Open http://127.0.0.1:8485, press **Create new node**, put your pages in `nodes/<node>/pages/` (`index.mu` is the home page), then press **Start**. New nodes start stopped, so nothing goes online before it is ready.

If `rnsd` is running, the nodes use it; otherwise kulupulipu runs its own Reticulum instance with your `~/.reticulum` config.

## Ways to run it

| How | Command | Notes |
|---|---|---|
| Terminal | `python kulupulipu.py` | log on screen, Ctrl+C stops it |
| App window | `python kulupulipu.py --app` | the UI in its own window (pywebview if installed, else Edge or Chrome); closing the window stops a server it started |
| Windows | `start.bat`, `start_hidden.vbs` | the second one runs with no window at all |
| Desktop icons | Settings > Shortcuts | desktop and app menu, Windows and Linux desktops |
| Debian, Ubuntu, Raspberry Pi | `bash install.sh` | systemd service at boot, see [Installer](#installer-debian-ubuntu-raspberry-pi) |
| pipx | `pipx install ./kulupulipu` | then `kulupulipu`; data in `~/.kulupulipu` |
| Docker | `mkdir kulupulipu-data && docker compose up -d` | see [Docker](#docker) |
| YunoHost | `sudo yunohost app install https://github.com/nebocamin/kulupulipu_ynh` | amd64, arm64 (Raspberry Pi), armhf; see [YunoHost](#yunohost) |

Only one server runs on a folder: the same identities can never be online twice. Started again with `--app`, it just opens the window.

### Installer (Debian, Ubuntu, Raspberry Pi)

```
sudo apt install git python3-pip
cd kulupulipu
bash install.sh
```

Run it as your normal user (not root): it uses `sudo` only to install the service. It:

1. installs `rns` if missing: in the venv when there is one (see [venv](#in-a-virtual-environment-venv)), otherwise it asks before installing it for your user (`pip --user`)
2. if the web UI port (8485) is already in use, asks for another one
3. asks whether to open the web UI to the local network (`0.0.0.0`); if yes, it asks for a password (empty = none)
4. asks the name of your first node (only if there are no nodes yet)
5. asks whether to install the systemd service `kulupulipu`: it starts at boot, as your user, from this folder, after `rnsd` when `rnsd.service` exists. If `kulupulipu` is already used by another folder, it asks a name for this one (e.g. `kulupulipu-2`), so several servers can run side by side.

Running it again is safe: it keeps your nodes, settings and service name, and restarts the service. Then (use your service name):

| What | Command |
|---|---|
| state | `python3 kulupulipu.py --status` (in a venv: `venv/bin/python3 kulupulipu.py --status`) |
| log | `journalctl -u kulupulipu -f` |
| stop, start, restart | `sudo systemctl stop kulupulipu` (`start`, `restart`) |
| update | `git pull`, then `sudo systemctl restart kulupulipu` |
| remove the service | `sudo systemctl disable --now kulupulipu && sudo rm /etc/systemd/system/kulupulipu.service && sudo systemctl daemon-reload` |

Under systemd `--stop` is refused (systemd would start it again): use `systemctl`. Restart from the web UI works.

**rnsd under another user.** Pages are served anyway, but `rnsd` refuses the status requests of other users: no Reticulum status in the web UI and no visitor names (the log says so). Give kulupulipu the same RPC key as `rnsd`. As the user of `rnsd`:

```
python3 -c "import RNS, os; print(RNS.Identity.full_hash(RNS.Identity.from_file(os.path.expanduser('~/.reticulum/storage/transport_identity')).get_private_key()).hex())"
```

then, in `~/.reticulum/config` of the kulupulipu user, under `[reticulum]`, add `rpc_key = <that key>` and restart kulupulipu. The key gives control of `rnsd`: keep it private.

### In a virtual environment (venv)

A venv keeps `rns` and its libraries inside the kulupulipu folder, apart from the system Python. On Debian, Ubuntu and Raspberry Pi OS first: `sudo apt install git python3-venv`.

**With the installer** (Debian, Ubuntu, Raspberry Pi), for a server that starts at boot:

```
cd kulupulipu
python3 -m venv venv
bash install.sh
```

The installer finds `venv` (or `.venv`) in the folder by itself, also when it is not activated: it installs `rns` in it and the service runs with the venv python. Running it again later keeps using the venv. A venv kept elsewhere (e.g. `~/venvs/nomad`) works too: activate it before `bash install.sh`. Nothing is installed outside a venv without asking: if no venv is in use, answer `n` and the installer stops with nothing changed. Then everything is as in [Installer](#installer-debian-ubuntu-raspberry-pi), with the venv python for the commands:

| What | Command |
|---|---|
| state | `venv/bin/python kulupulipu.py --status` |
| log | `journalctl -u kulupulipu -f` |
| update | `git pull`, `venv/bin/pip install -U rns`, then `sudo systemctl restart kulupulipu` |

**By hand** (Linux, macOS, Raspberry Pi):

```
cd kulupulipu
python3 -m venv venv
venv/bin/pip install rns
venv/bin/python kulupulipu.py
```

Windows:

```
cd kulupulipu
python -m venv venv
venv\Scripts\pip install rns
venv\Scripts\python kulupulipu.py
```

Then as in [Quick start](#quick-start): open http://127.0.0.1:8485, press **Create new node**, then **Start**. Ctrl+C stops the server.

Use the venv python for every command: `venv/bin/python kulupulipu.py --status` (also `--stop`, `--new-node NAME`, `--app`, ...), or run `source venv/bin/activate` (Windows `venv\Scripts\activate`) once in the terminal and then plain `python`. To update: `git pull` and `venv/bin/pip install -U rns`. Desktop icons made from Settings > Shortcuts use the venv by themselves.

**As a command**: `venv/bin/pip install .`, then `venv/bin/kulupulipu` (data in `~/.kulupulipu`).

**Where Reticulum runs.** The venv always needs its own `rns`: it is the library kulupulipu is made of. Who runs the Reticulum network is up to you:

- *rnsd already installed for your user, kulupulipu in a venv*: nothing else to do. kulupulipu connects to the running `rnsd` and the installer starts it after `rnsd.service`; when `rnsd` restarts, kulupulipu reconnects by itself. Run kulupulipu as the same user as `rnsd` (otherwise see *rnsd under another user* above) and keep the two `rns` close in version (`pip install -U rns` on both).
- *Everything in the venv, no rnsd*: kulupulipu runs Reticulum by itself, with the interfaces of `~/.reticulum/config`. Nothing is installed outside the venv. While it runs, other programs (NomadNet, rBrowser) can use it as their shared instance; they are cut off while kulupulipu restarts.
- *Everything in the venv, rnsd from the venv*: `rns` in the venv also has `venv/bin/rnsd`. Make it a service, then run the installer (it finds `rnsd.service` and starts after it). From the kulupulipu folder:

```
python3 -m venv venv
venv/bin/pip install rns
sudo tee /etc/systemd/system/rnsd.service >/dev/null <<EOF
[Unit]
Description=Reticulum rnsd (venv)
After=network-online.target
Wants=network-online.target

[Service]
User=$USER
ExecStart=$PWD/venv/bin/rnsd --service
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable --now rnsd
bash install.sh
```

If the web UI port is already in use (for example another kulupulipu), the server stops with a message: change `port` in the `[webui]` section of `server.cfg` and start it again.

## Command line

`python kulupulipu.py [options]`, or `kulupulipu [options]` when installed with pip or pipx.

**Starting the server**

| Option | |
|---|---|
| *(none)* | run, log on the terminal |
| `--app` | also open the web UI in an app window (pywebview if installed, else Edge or Chrome); closing it stops a server it started. If the server already runs, only opens the window |
| `--service` | quiet: only warnings and errors on the terminal or journal, full log in `logs/server.log` |
| `--no-webui` | no web interface; the console commands below still work |
| `--verbose` | Reticulum debug log |
| `--base DIR` | folder with `server.cfg`, `nodes/` and `data/`. Default: next to the program, `~/.kulupulipu` when installed with pip or pipx |

**Commands to the running server** (on the same folder, so with the same `--base`)

| Option | |
|---|---|
| `--status` | nodes (running or stopped), interfaces, visitors connected now |
| `--json` | with `--status` or `--memory`: the raw data |
| `--memory` | what the server holds in RAM (threads, objects, Reticulum and kulupulipu tables); start the server with `NS_TRACEMALLOC=1` in the environment to also see allocations by line and what grew since the first `--memory` |
| `--log [N]` | last N lines of the log (60 if N is left out) |
| `-f`, `--follow` | with `--log`: keep showing new lines (Ctrl+C to stop) |
| `--node ID` | with `--log`: only this node |
| `--stop` | stop it, also a hidden one (refused under systemd: use `systemctl stop kulupulipu`) |
| `--start-node NODE` | start one node (id or name), it stays enabled |
| `--stop-node NODE` | stop one node, it stays disabled; the others keep running |
| `--restart-node NODE` | restart one node |
| `--announce NODE` | announce one node now |
| `--block LXMF` | block a peer on every node |
| `--reason TEXT` | with `--block`: the reason shown to it |
| `--mode MODE` | with `--block`: `page` (default, a page with the reason), `silent`, `tarpit` or `maze` |
| `--unblock LXMF` | remove a peer from the blocklist |
| `--blocklist` | print the blocklist (identity hash, LXMF address, reason) |
| `--export-blocklist FILE` | save it to a text file |

`NODE` and `ID` are the node's **id**: the name of its folder in `nodes/` (`nodes/micron-artist` → `micron-artist`), printed as `id` by `--status`. `NODE` can also be the name shown in the web UI (any case, in quotes if it has spaces). Not the address hash.

```
python kulupulipu.py --status                     # Micron Artist  [running]  id micron-artist  6591...
python kulupulipu.py --stop-node micron-artist
python kulupulipu.py --start-node "Micron Artist"
```

**Working on the files** (no running server needed; restart it afterwards)

| Option | |
|---|---|
| `--new-node NAME` | create a node folder, with a new identity and a sample `index.mu` |
| `--set-password` | set the web UI password (empty = no password); with the server running it applies at once, no restart |

**Other**: `--version`, `-h` / `--help`.

## Web UI

| | |
|---|---|
| ![Stats](docs/stats.png) | ![Logs](docs/logs.png) |
| **Stats**: requests and traffic per node, or all nodes added up, over 1 hour (per minute), 24 hours, 7, 14, 30 or 90 days, top pages and files, identified visitors | **Logs**: live, one color per node, filters for pages, visitors, files and warnings |

- **Overview**: nodes with a requests chart, Reticulum interfaces, the clients connected now (a closed link stays there greyed for a minute), the incoming connections history (folded until you open it; newest first, 20 at a time, pages visited per link; the last 1000 per node, in `data/history.jsonl`)
- **Settings**: server, web UI and node settings, identity, backup and restore, blocklist, removed nodes, shortcuts
- **Edit pages**: a file manager with an editor on each node; a saved page is served at once
- The address shown in the UI can be copied with one click; on a phone the layout follows

The web UI listens on 127.0.0.1:8485. To reach it from other devices set `host = 0.0.0.0` in `server.cfg` (or answer yes in `install.sh`) and set a password: whoever reaches the UI can manage the nodes. Over the network, editing pages and handling identities need the password.

### Password and access

A safety rule: the UI can be reached from the network, so what touches files and identities is never open to a stranger.

| | From the server's computer | From another device (LAN, VPN) |
|---|---|---|
| **No password set** | everything | everything except the actions below marked *password* |
| **Password set** | login, then everything | login, then everything except *this computer only* |

| Needs the password over the network | Only from the server's computer |
|---|---|
| Edit pages and files (save, new, rename, delete, upload) | Setting the first password (when none is set yet), unless *Trust local network* is on |
| | Turning *Trust local network* on or off (or with the password) |
| | Settings > Shortcuts (desktop icons) |
| Import existing node (autoscan, folders, upload) | Open folder (the system's file window) |
| Download a node's identity or backup | Browse folders on this computer (import) |
| Restore from backup, Trash restore and delete for good | |
| New or imported identity of a node | |

Everything else (start, stop, settings, stats, logs, blocklist, honeypots) works from any device that reaches the UI. Set the password on the server's computer, from Settings > Web UI password or with `--set-password` (from another device it can only be changed once one is set, after login: otherwise a stranger could set one and lock you out); once set, every browser has to log in, the server's own included. Console commands (`--status`, `--stop`, ...) keep working on the server's computer.

On a headless server (ssh): `--set-password` on the running server applies at once, no restart. Alone at home? Settings > Server > **Trust local network** (`[webui] trust_lan = yes`) lets the first password be set from any device on your LAN (192.168.x, 10.x, 172.16-31.x): only if you trust everyone on that network and Wi-Fi.

## Nodes

```
nodes/my-node/
  node.cfg      settings (also from the web UI)
  identity      the node's private key: keep it private
  pages/        .mu pages, index.mu is the home page
  files/        downloads, served as /file/...
  data/         counters
  plugin.py     optional, dynamic pages
```

Pages are read at each request, so a changed page is served at once. New and deleted files are picked up every 5 minutes (`rescan_interval`), at once with **Rescan pages** or when saved in the editor.

| Setting | Default | |
|---|---|---|
| `name` | | name in NomadNet and in the announces |
| `enabled` | yes | start with the server |
| `announce_at_start` | yes | after a restart a node is reachable only once it announces again |
| `announce_interval` | 360 | minutes, 0 = only at start |
| `require_identify` | no | only visitors who identify see the pages |
| `requests_per_minute` | 120 | per visitor, 0 = no limit |
| `show_on_pages` | yes | replace `{{visits}}`, `{{visits_total}}`, `{{visits_today}}` |
| `footer.visits` | yes | a visits line at the bottom of pages without their own counter |
| `footer.watermark` | yes | a "served by kulupulipu" line |

**Backup node** saves a zip with identity, settings, pages, files and counters; **Restore from backup** brings it back with the same address. **Import existing node** brings in a node of NomadNet or another server (see [Moving an existing node here](#moving-an-existing-node-here)). **Import identity** gives a node the address of an existing one. Two nodes of a server can never share an identity.

## Counters

Every request is counted, reloads and identified visitors included. A page asked again by the same visitor within 10 seconds is a *refresh* (partials that reload themselves), shown apart. Links that open many pages fast are marked as probable crawlers, and still counted. Traffic is counted apart: content sent per page and file, link traffic in and out. Counters are saved every 30 seconds and when the server stops.

## Dynamic pages

- **Executable pages**, as in NomadNet: a `.mu` with a shebang (`#!/usr/bin/env python3`) and `chmod +x` runs at each request and what it prints is the page. Form fields and the visitor arrive as environment variables (`field_*`, `var_*`, `link_id`, `remote_identity`). On Windows pages with a Python shebang run too.
- **Plugins**: a `plugin.py` in the node folder, loaded inside the server when the node starts. No new process per request, also on Windows, and it gets the visitor's LXMF address and name.

```python
PATHS = ["/page/guestbook.mu"]           # the pages this plugin makes

def start(node):                         # optional: when the node starts
    node.log("guestbook ready")

def page(path, data, who=None, who_name="", link_id=None):
    return ">Guestbook\n\nHello " + (who_name or "stranger") + "\n"

def stop():                              # optional: when the node stops
    pass
```

| | |
|---|---|
| `PATHS` | the pages the plugin answers. They show in the page list and win over a file with the same name |
| `paths()` + `handles(path)` | instead of `PATHS`, for pages that change: `paths()` lists them, `handles(path)` says True for each path the plugin answers (for example everything under `/page/forum/`) |
| `start(node)` | runs once. `node.folder`, `node.pages_path`, `node.files_path`; `node.log(text, "info"/"warn"/"error")` writes to the node's log. Start threads or background programs here |
| `page(...)` | `path` as asked (`/page/guestbook.mu`); `data` the form fields and variables (`field_*`, `var_*`) or None; `who` the visitor's LXMF address if they identified, `who_name` their announced name, `link_id` the link. Returns micron as text or bytes |
| `stop()` | at node stop or restart: stop what `start` started |

- A change to `plugin.py` counts after **Restart** of the node. Errors go to the node's log: an error in `page()` shows the visitor "Error while making this page, try again later."
- Plugin pages get the footer and the `{{visits}}` counters like the others.
- Helper modules (`import board`) are found in the node folder. Plugins of all nodes share one Python process: give their helper modules distinct names.
- Another file name: `plugin = myfile.py` in the `[node]` section of `node.cfg`.

## Moving an existing node here

A node's address comes from its `identity` file (the private key). Give that file to a node of kulupulipu and the node keeps its address: visitors, bookmarks and links keep working.

**What you need from the old node**

| | NomadNet | `rns_server_page.py` and similar |
|---|---|---|
| identity | `~/.nomadnetwork/storage/identity` | the `identity` file in its folder |
| pages | `~/.nomadnetwork/storage/pages/` | its `pages/` |
| files | `~/.nomadnetwork/storage/files/` | its `files/` |
| counters | - | `data/visits.json`, if any |

NomadNet may use `~/.config/nomadnetwork/` instead of `~/.nomadnetwork/`; `pages_path` and `files_path` in the `[node]` section of its `config` can point elsewhere. On Windows `~` is `C:\Users\<you>`.

**With Import existing node**

Overview > **Import existing node** does steps 1-4 below for you:

> **From another device** (LAN, VPN) import needs a web UI password: set it on the server's computer (Settings > Web UI password, or `--set-password`), log in, then import. Without it the dialog says so. It is a safety rule: import lists the server's folders and copies identities, so over the network only someone who knows the password can do it.

- **Autoscan import** searches the computer running the server for folders with an `identity` and `pages/` with `.mu` pages (NomadNet, `rns_server_page.py` and similar, also inside venvs like `~/.venvs/<name>/`) and lists them with name, path, pages and address.
- **Manual import** lets you choose the old folder yourself: **Browse folders** opens the system's folder window (on the server's own computer), or move through the folders in the window (for NomadNet, `.nomadnetwork` in your home folder). A folder without an identity is imported with a new address.

The name comes from the old config (NomadNet `node_name`, `display_name` of `config.cfg.owr` or `config.cfg`), and you can change it. Identity, pages, files and `data/visits.json` are copied into a new node; the old folder is not touched. Without `.mu` pages there is nothing to import and no node is made. The new node stays stopped: do steps 5 and 6. Like editing pages, it works from the server's own computer or with a password set.

**By hand**

1. **Create new node**, with the name the old node had. It starts stopped, so its new identity never goes on the network.
2. Settings > Node > **Import identity**, choose the old `identity` file. The address shown under the node changes to the old one: check it is the one you know.
3. Copy the old pages into `nodes/<node>/pages/` and the files into `nodes/<node>/files/` (Settings shows where they are, **Open folder** opens them). The old `index.mu` replaces the sample one. On Linux copy with `cp -a`, so executable pages stay executable; `.allowed` lists work as in NomadNet.
4. Optional: copy `data/visits.json` into `nodes/<node>/data/`. The old counts are added to the new ones, once.
5. Stop the old node:
   - NomadNet: in its `config`, section `[node]`, set `enable_node = no` and restart it. NomadNet keeps working as a messenger with the same LXMF address: only the node moves.
   - another server: stop it and disable its service (`sudo systemctl disable --now NAME`).
6. Press **Start** on the node, then **Announce**. Open it from another computer (NomadNet, MeshChat, rBrowser) to check.

Never serve the same node from two places at once: the network would see two nodes with one address.

**Pages that a program keeps writing**

If a script regenerates the pages, point it to `nodes/<node>/pages/`, or replace the `pages/` folder with a link to the old one:

```
rm -r nodes/my-node/pages && ln -s /path/old/pages nodes/my-node/pages        # Linux, macOS
rmdir /s /q nodes\my-node\pages & mklink /J nodes\my-node\pages C:\path\old\pages  # Windows
```

**Code that made pages inside the old server**

It becomes the node's `plugin.py` (see [Dynamic pages](#dynamic-pages)). A program that runs in the background, like a page generator, can be started by the plugin with the node and stopped with it:

```python
import subprocess, sys
proc = None

def start(node):
    global proc
    proc = subprocess.Popen([sys.executable, "/path/generator.py", "--loop"])

def stop():
    if proc:
        proc.terminate()
```

## Visitors and blocking

Peers that identify are listed with their LXMF address and, when they announced one, their name. **Block** keeps a peer out of one node or all of them, with a reason, in four ways: a page with the reason, *silent* (dropped), *tarpit* (connected, no answers: time lost for a crawler, no bytes on the mesh) or *maze* (honeypots only). A link that did not identify can be blocked until it disconnects. **Export as text** writes the blocklist with identity hashes.

**Blackhole** adds a peer's identity to Reticulum's blackhole, by hand only: the local Reticulum instance drops its announces and the paths to its destinations, for every program using it. To share it, Reticulum transport nodes can publish their blackhole (`publish_blackhole`) and others can follow it (`blackhole_sources`).

## Group chats

![Groups](docs/groups.png)

The **Groups** tab runs LXMF group chats with [reticulum-group-chat](https://github.com/thatSFguy/reticulum-group-chat) (`fwdsvc`). Each group is an address people add as a contact in Sideband, MeshChat, Columba or NomadNet. They send `/join` once, and from then on every message they send reaches all the members. `/?` lists the commands.

- **fwdsvc**: **Install fwdsvc** downloads the latest release for your computer (Linux amd64/arm64/armv7/armv6, Windows amd64, macOS arm64) into `bin/`, after checking it against the release's SHA256SUMS. The same button updates it later. You can also build it yourself (`go build ./cmd/fwdsvc`, Go 1.26 or newer) and put it in `bin/` or in the PATH, or set its path in Settings (`[groups] binary`). Installing it, and changing its path, needs a password or this computer, as editing pages does.
- **One process per group.** Every group has its own folder `groups/<id>/`: `group.cfg` (your settings), `identity` (the group's address), and fwdsvc's files (`state.json` holds members and bans; `history.json`, `groupinfo.json` and `outbound.json` are also there). kulupulipu writes `config.toml` from `group.cfg` at every start; **Show config.toml** displays it. A group that stops unexpectedly starts again after 10 s, 30 s, 1 min, 2 min, then every 5 min. A group with no working Reticulum connection is restarted in the same way: fwdsvc never retries a connection that failed at start. Settings that fwdsvc refuses stop the group and show the reason.
- **No Reticulum setup.** The groups join this server's Reticulum through a built-in bridge on `127.0.0.1:37440` (`[groups] bridge_port`). Reticulum sees each group as a local program, like NomadNet or Sideband. You don't need a TCPServerInterface or `enable_transport`, with `rnsd` or with the server's own instance. If you prefer, a group can connect on its own to TCPServerInterfaces instead (setting *Reticulum connection*, `host:port`; interfaces with IFAC are not supported).
- **Managing a group**:
  - **Members**: list them, change a role (user, mod, admin), rename, remove, ban and unban, add an address directly (for invite-only groups), and resume members who paused with `/pause`.
  - **Description and pins**: the description is what `/info` returns; pinned messages are what `/pins` shows.
  - **Recent messages**: the history that new members get replayed.
  - **Settings**: name, invite only, admins and mods, limits, attachments, replay, pruning, stamps, propagation.
  - fwdsvc's log goes into the server log, so you can filter it in the Logs tab.

  fwdsvc keeps its files in memory while it runs. Changes to members, bans, the description and pins are therefore written while the group is stopped: a running group stops for a few seconds and starts again. Admins and mods can also manage the group from their chat app (`/adduser`, `/kick`, `/ban`, `/setinfo`, `/pin`, `/usermode`...). To find someone's address, have them write to the group once and look for the *new sender contact* log line.
- **Removing a group** moves its folder to `groups/.trash`, identity included. **Export identity** saves the group's private key.

## Honeypot nodes

![Honeypot](docs/honeypot.png)

Hidden behind advanced mode: click the logo in **About** five times (saved in server.cfg, `[webui] advanced`, the same in every browser). A honeypot is a node full of believable bait pages with trap links that people never see and crawlers follow. Whoever opens a trap, hops to a new link for every page, or reads too many pages too fast is caught: by its LXMF address if it identified, otherwise for the rest of its link. Caught peers can get a tarpit or a maze that never runs out and is never refused (fake pages, fake file downloads or both), so a crawler walks it until it disconnects, and keep getting it when they come back. They go into the blocklist only if you turn on *Put caught visitors in the blocklist*. The Honeypot tab keeps the connection history, the known crawlers and whether they come back, even on new honeypots. Both lists have **Export as text**: the peer connections as shown (filter and order), the known crawlers with every honeypot they visited and what they took from it (requests, bytes sent, maze answers). **Clear list** empties the known crawlers in the web UI only: nothing is deleted, they stay caught, and one that comes back shows again with all its data. A peer caught by several honeypots is one row that names them all, with the maze pages and files it took listed by name. The stats add up all the honeypots, or show one, like the Stats tab: requests, traffic and a chart, with the maze counted apart from the bait pages. **Slow maze** (honeypot settings): every fake page or file is answered late, so a crawler's page budget costs it more time. *Adaptive* answers just before the visitor's request times out (worked out from the link's round trip, about 10 s with Reticulum's default timeout); *fixed* waits the seconds you choose. Longer than the client's timeout and the crawler gets nothing to follow. The time held shows in the peer list. **Release from maze** takes a link that did not identify out of the maze: it gets the real pages again until it opens a trap again; a new link starts fresh. **Addresses** (honeypot settings, 1 to 3): the same pages on more addresses, announced as "<name> N1", "N2", "N3" two seconds apart; crawlers keep a page budget per node, so each address catches more. An identity that connects to every address within *multi_seconds* (600 by default) is caught like a trap: people pick one node from a list, crawlers take them all. New honeypots answer with the maze and keep caught peers out of the blocklist. Live clients and the peer list show how many hops away a link came from, and its interface when Reticulum tells it (with rnsd, for identified peers: the interface rnsd uses to reach them). Turning advanced mode off stops every honeypot, which stays stopped until started again, and hides them from all tabs; the blocklist stays as it is.

## Docker

```
mkdir kulupulipu-data
KULUPULIPU_PASSWORD=yourpassword docker compose up -d
```

The UI is on port 8485, everything else in `kulupulipu-data/`: settings, nodes, identities, counters, logs and the Reticulum config (`kulupulipu-data/reticulum/config`, created at the first start: add an interface, Docker networks have no peers for AutoInterface). The compose file runs as user 1000:1000 so the files stay yours, and comments show how to use the host's `rnsd` instead. Environment variables: `KULUPULIPU_PASSWORD` (web UI password), `KULUPULIPU_PORT` (UI port inside the container, default 8485), `KULUPULIPU_RNS_CONFIG` (Reticulum config folder, default `/data/reticulum`). Console commands: `docker compose exec kulupulipu python /app/kulupulipu.py --base /data --status`. **Stop server** in the UI is restarted by Docker; use `docker compose stop`.

## YunoHost

kulupulipu has a [YunoHost](https://yunohost.org) package: [nebocamin/kulupulipu_ynh](https://github.com/nebocamin/kulupulipu_ynh). It works on amd64 servers and on a Raspberry Pi (arm64 or armhf).

```
sudo yunohost app install https://github.com/nebocamin/kulupulipu_ynh
sudo yunohost app upgrade kulupulipu -u https://github.com/nebocamin/kulupulipu_ynh
```

The package does the following:

- It installs kulupulipu in a Python venv, with the fwdsvc release for your architecture.
- It serves the web UI under your domain, behind YunoHost's login. Only admins have access by default.
- It runs kulupulipu as a systemd service. YunoHost backups, restores and URL changes work as usual.

Your data (nodes, groups and their identities, and the Reticulum config) is in `/home/yunohost.app/kulupulipu`. kulupulipu runs its own Reticulum instance there, with the AutoInterface for the local network; the package opens UDP ports 29716, 29717 and 42671 for it. At install you can name a Reticulum node to connect to over the Internet. If the server already runs Reticulum, connect to it with a `TCPClientInterface` (e.g. `127.0.0.1:4242`) instead of opening a second server on the same port: see the package's admin docs. The package also has a script that moves a group chat run by hand with fwdsvc into kulupulipu, keeping its address and members.

kulupulipu is not in the YunoHost catalogue, because its licence restricts some uses. YunoHost asks you to confirm the install of an app from outside the catalogue.

## Resources

On a Debian server with three busy nodes and a plugin, the process uses about 95 MB: about 36 MB are Python and Reticulum, the rest the nodes, counters and the plugin's data. An empty server uses about 47 MB.

## History

Every version: [CHANGELOG.md](CHANGELOG.md). Below, what nomad-server brought in the versions kulupulipu is based on.

### nomad-server 0.1.4

- Save buttons grey until something changes, then highlighted; a reminder bottom right lists what is not saved yet, also from other tabs, and the browser warns before leaving.
- Changes typed in Settings are kept when you switch tab; changing node asks before discarding them.
- Restart hints only when needed: the server names the settings that wait for a restart, the node only for a new plugin file.
- Plugin file field empty by default (plugin.py is still used if the file is there).
- Fixed: the Enabled box now starts or stops the node at once.
- New console commands `--start-node`, `--stop-node`, `--restart-node`, `--announce`; node id in `--status`.
- `--memory`: what the running server holds in RAM.
- Connections history in the Overview folded by default.

Thanks to Cascafico for the bugs found in 0.1.3.

### nomad-server 0.1.3

Every version: [CHANGELOG.md](CHANGELOG.md).

- Programs without Python: CLI and APP for Windows, (nomad-server releases; there are no such builds of kulupulipu).
- App window with pywebview (`--app`, and the APP exe).
- Dark theme by default.
- Advanced mode saved in `server.cfg`, the same in every browser.
- Import from another device: the reason shown when refused.
- Autoscan finds nodes inside venvs, skips kulupulipu's own folder.
- The first web UI password can only be set on the server's computer. See [Password and access](#password-and-access).
- Live clients keep a closed link for a minute: short visits no longer slip by unseen.
- Incoming connections history in the Overview, with the pages visited.
- `--set-password` applies at once on a running server; optional *Trust local network* for the first password.

### nomad-server 0.1.2

- Import existing node: autoscan or folder explorer.
- Import from a remote browser: folder upload.
- Restore button renamed Restore from backup.
- Stopped nodes show their pages and files.
- Nodes announced again when rnsd comes back.
- Honeypots: up to 3 addresses, N1 N2 N3.
- Same peer on every address: caught.
- New honeypots answer with the maze.
- Hops and interface of incoming links.
- Stats: All nodes added up.
- Reload button in the header.

### nomad-server 0.1.1

- Maze answers: pages, files or both.
- Maze never refused, no rate limit.
- Trap pages shown as traps, not blocked.
- Peer list: newest or oldest first, rows stay still.
- Up to 60 pages listed per connection.
- Honeypot lists: Export as text.
- One row per peer on all the honeypots.
- Maze pages and files listed by name.
- Honeypot stats: one block with a chart.
- Slow maze: fixed or adaptive delay, pages and files.
- Install guide PDF, English and Italian.
- Stats periods: 1 hour, 24 hours, 7 to 90 days.
- Known crawlers: what each one took.
- Release from maze, for links.
- Honeypot tab stays still while rows arrive.
- Known crawlers: Clear list (nothing deleted).

## Credits

- [nomad-server](https://github.com/fr33n0w/nomad-server) by fr33n0w: kulupulipu is nomad-server 0.1.4 with group chats added; everything else in it is fr33n0w's work.
- [reticulum-group-chat](https://github.com/thatSFguy/reticulum-group-chat) by thatSFguy: fwdsvc, the group chat server the Groups tab runs.
- The logo is *kulupu* (group) written inside *lipu* (page) in [sitelen pona](https://sitelen.pona.la/), the toki pona script. The wordmark is set in [Ubuntu](https://design.ubuntu.com/font) Medium (Ubuntu Font Licence 1.0) and turned into outlines, so the font is not embedded. Ubuntu is a trademark of Canonical Ltd; kulupulipu is not connected to Canonical.
- [Reticulum](https://github.com/markqvist/Reticulum) and [NomadNet](https://github.com/markqvist/NomadNet) by Mark Qvist: kulupulipu is built on Reticulum and serves pages the way NomadNet does. It uses the Reticulum License, as Reticulum does.
- [rns_server_page](https://github.com/SebastianObi/RNS-Tools/tree/main/rns_server_page) by Sebastian Obele: the page server this project grew out of: it began as counters, stats and a web UI added to it, then became a server of its own. It still reads its node folders and imports its `visits.json`. Its MIT notice is in [LICENSE](LICENSE).

## License

[Reticulum License](LICENSE), as Reticulum itself.
