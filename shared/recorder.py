import contextvars
import json
import os
import threading
import time
from datetime import datetime, timezone

from arcade import PLAYER_ID, REPORT_RUN, REQUEST_ID

CALLS = []
USAGE = contextvars.ContextVar("usage", default=None)
_lock = threading.Lock()


def stamp(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).isoformat(timespec="milliseconds")


def start_usage():
    usage = {"input_tokens": 0, "output_tokens": 0, "calls": 0}
    USAGE.set(usage)
    return usage


def record(game, step, started, input_tokens, output_tokens, model, outcome="ok", retries=0, ended=None):
    ended = ended or time.time()
    row = {
        "game": game, "run": REPORT_RUN.get(), "step": step,
        "started_at": stamp(started), "ended_at": stamp(ended), "seconds": round(ended - started, 4),
        "input_tokens": int(input_tokens or 0), "output_tokens": int(output_tokens or 0),
        "model": model, "outcome": outcome, "retries": retries,
        "request_id": REQUEST_ID.get(), "player_id": PLAYER_ID.get(),
    }
    usage = USAGE.get()
    with _lock:
        if usage is not None:
            usage["input_tokens"] += row["input_tokens"]
            usage["output_tokens"] += row["output_tokens"]
            usage["calls"] += 1
        CALLS.append(row)
        if len(CALLS) > 5000:
            del CALLS[:1000]
        path = os.environ.get("RECORDER_FILE", "").strip()
        if path:
            with open(path, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(row) + "\n")
    return row
