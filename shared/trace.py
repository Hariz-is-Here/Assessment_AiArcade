import json
import os
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from arcade import PLAYER_ID, REQUEST_ID, ROOT, flag, int_setting, setting

_lock = threading.Lock()
_last_purge = [0.0]


def folder():
    path = Path(setting("TRACE_DIR", str(ROOT / "traces"))) / setting("SERVICE_NAME", "arcade")
    path.mkdir(parents=True, exist_ok=True)
    return path


def purge_old():
    keep = int_setting("TRACE_KEEP_DAYS", 3) * 86400
    for file in folder().glob("*.jsonl"):
        if time.time() - file.stat().st_mtime > keep:
            file.unlink(missing_ok=True)


def trace(game, step, system, user, reply, **meta):
    if not flag("TRACE_ENABLED"):
        return
    line = {"time": datetime.now(timezone.utc).isoformat(timespec="milliseconds"), "game": game, "step": step,
            "request_id": REQUEST_ID.get(), "player_id": PLAYER_ID.get(), "system": system, "user": user,
            "reply": reply, **meta}
    path = folder() / f"{datetime.now(timezone.utc):%Y-%m-%d}.jsonl"
    with _lock:
        new = not path.exists()
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(line, default=str) + "\n")
        if new:
            try:
                os.chmod(path, 0o600)
            except OSError:
                pass
        if time.time() - _last_purge[0] > 3600:
            _last_purge[0] = time.time()
            purge_old()
