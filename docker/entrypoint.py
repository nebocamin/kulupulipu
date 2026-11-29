"""Container start: settings that only make sense in Docker, then the server.

  KULUPULIPU_PASSWORD    web UI password (empty = keep the one in server.cfg)
  KULUPULIPU_RNS_CONFIG  Reticulum config folder (default /data/reticulum: own instance)
  KULUPULIPU_PORT        web UI port inside the container (default 8485)
Extra arguments go to kulupulipu.py (e.g. --verbose).
"""
import os
import sys

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, APP)
from kserver import config  # noqa: E402

BASE = os.environ.get("KULUPULIPU_BASE") or "/data"

cfg = config.Config(os.path.join(BASE, "server.cfg"), config.SERVER_DEFAULTS, config.SERVER_TEMPLATE)
values = {"webui": {"host": "0.0.0.0", "port": os.environ.get("KULUPULIPU_PORT") or "8485"},
          "server": {"rns_config": os.environ.get("KULUPULIPU_RNS_CONFIG") or os.path.join(BASE, "reticulum")}}
if os.environ.get("KULUPULIPU_PASSWORD"):
    values["webui"]["password"] = config.hash_password(os.environ["KULUPULIPU_PASSWORD"])
cfg.set(values)
if not cfg.get("webui", "password"):
    print("No web UI password: anyone reaching port %s can manage the server. Set KULUPULIPU_PASSWORD." % values["webui"]["port"])

script = os.path.join(APP, "kulupulipu.py")
os.execv(sys.executable, [sys.executable, script, "--base", BASE, "--service"] + sys.argv[1:])
