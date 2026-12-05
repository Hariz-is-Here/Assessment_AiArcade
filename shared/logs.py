import json
import logging
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path

import recorder
from arcade import PLAYER_ID, REQUEST_ID, ROOT, float_setting, int_setting, setting

SERVICE_NAME = setting("SERVICE_NAME", "arcade")
NEVER_LOG = {"password", "password_again", "new_password", "current_password", "token", "access_token",
             "refresh_token", "api_key", "llm_api_key", "secret", "internal_secret", "authorization", "cookie",
             "set_cookie", "prompt", "system_prompt", "solution", "killer", "answer_key", "correct", "email",
             "mail_password"}
MAX_FIELD_LENGTH = 300

_logger = logging.getLogger("arcade.events")
_logger.propagate = False
_logger.setLevel(logging.INFO)


def setup(service=None):
    global SERVICE_NAME
    SERVICE_NAME = service or SERVICE_NAME
    _logger.handlers.clear()
    stream = logging.StreamHandler(sys.stdout)
    stream.setFormatter(logging.Formatter("%(message)s"))
    _logger.addHandler(stream)
    folder = Path(setting("LOG_DIR", str(ROOT / "logs")))
    try:
        folder.mkdir(parents=True, exist_ok=True)
        handler = TimedRotatingFileHandler(folder / f"{SERVICE_NAME}.log", when="midnight", utc=True,
                                           backupCount=int_setting("LOG_KEEP_DAYS", 7), encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(message)s"))
        _logger.addHandler(handler)
    except OSError:
        pass


def new_request_id():
    return "req_" + uuid.uuid4().hex[:12]


def hidden(name):
    lowered = name.lower()
    return lowered in NEVER_LOG or any(word in lowered for word in ("password", "secret", "token", "api_key", "cookie"))


def clean_fields(fields):
    cleaned = {}
    for name, value in fields.items():
        if hidden(name):
            continue
        if isinstance(value, dict):
            value = clean_fields(value)
        elif isinstance(value, str) and len(value) > MAX_FIELD_LENGTH:
            value = value[:MAX_FIELD_LENGTH] + "..."
        cleaned[name] = value
    return cleaned


def log_event(level, event, request_id=None, **fields):
    line = {
        "time": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        "service": SERVICE_NAME, "level": level.upper(), "event": event,
        "request_id": request_id or REQUEST_ID.get() or None,
        "player_id": fields.pop("player_id", None) or PLAYER_ID.get() or None,
    }
    line.update(clean_fields(fields))
    if not _logger.handlers:
        setup()
    _logger.log(getattr(logging, level.upper(), logging.INFO), json.dumps(line, default=str))
    return line


def cost_of(input_tokens, output_tokens):
    return round((input_tokens * float_setting("PRICE_INPUT_PER_M", 0)
                  + output_tokens * float_setting("PRICE_OUTPUT_PER_M", 0)) / 1_000_000, 8)


def record_model_call(game, step, request_id, started, input_tokens, output_tokens, model, outcome="ok", retries=0,
                      error=None):
    ended = time.time()
    recorder.record(game, step, started, input_tokens, output_tokens, model, outcome, retries, ended)
    log_event("INFO" if outcome in ("ok", "retry") else "WARNING", "model_call", request_id, game=game, step=step,
              model=model, input_tokens=input_tokens, output_tokens=output_tokens,
              latency_ms=int((ended - started) * 1000), cost=cost_of(input_tokens, output_tokens), outcome=outcome,
              **({"error": error} if error else {}))


def timed_model_call(game, step, request_id, call, retries=0):
    started = time.time()
    try:
        result = call()
    except TimeoutError:
        recorder.record(game, step, started, 0, 0, os.environ.get("LLM_MODEL", "fake"), "timeout", retries)
        log_event("WARNING", "model_call", request_id, game=game, step=step, outcome="timeout",
                  latency_ms=int((time.time() - started) * 1000))
        raise
    except Exception as error:
        recorder.record(game, step, started, 0, 0, os.environ.get("LLM_MODEL", "fake"), "error", retries)
        log_event("WARNING", "model_call", request_id, game=game, step=step, outcome="error",
                  error=type(error).__name__, latency_ms=int((time.time() - started) * 1000))
        raise
    ended = time.time()
    recorder.record(game, step, started, result["input_tokens"], result["output_tokens"], result["model"],
                    "ok" if not retries else "retry", retries, ended)
    log_event("INFO", "model_call", request_id, game=game, step=step, model=result["model"],
              input_tokens=result["input_tokens"], output_tokens=result["output_tokens"],
              latency_ms=int((ended - started) * 1000),
              cost=cost_of(result["input_tokens"], result["output_tokens"]),
              outcome="ok" if not retries else "retry")
    return result
