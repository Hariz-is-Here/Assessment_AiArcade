import contextvars
import hmac
import os
from pathlib import Path

from dotenv import dotenv_values, load_dotenv

ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = Path(os.environ.get("ARCADE_ENV_FILE") or ROOT / ".env")
MODEL_FILE = ENV_FILE.with_name(".env.model")
if MODEL_FILE.is_file():
    for _name, _value in dotenv_values(MODEL_FILE).items():
        if _value and _value.strip() and _name not in os.environ:
            os.environ[_name] = _value.strip()
load_dotenv(ENV_FILE)

DEFAULTS = {"LLM_PROVIDER": "fake", "LLM_MODEL": "fake", "LLM_API_KEY": "", "LLM_BASE_URL": "",
            "LLM_REASONING_EFFORT": ""}

REQUEST_ID = contextvars.ContextVar("request_id", default="")
PLAYER_ID = contextvars.ContextVar("player_id", default="")
REPORT_RUN = contextvars.ContextVar("report_run", default="")


def setting(name, default=None):
    value = os.environ.get(name, "").strip()
    if value:
        return value
    if default is None:
        raise RuntimeError(f"{name} is not set. Add it to .env")
    return default


def int_setting(name, default):
    return int(setting(name, str(default)))


def float_setting(name, default):
    return float(setting(name, str(default)))


def flag(name, default=False):
    return setting(name, "true" if default else "false").lower() in ("1", "true", "yes", "on")


def llm_settings():
    values = {name: setting(name, default) for name, default in DEFAULTS.items()}
    if values["LLM_PROVIDER"].lower() != "fake" and not values["LLM_API_KEY"]:
        raise RuntimeError("LLM_API_KEY is not set. Add it to .env.model (or .env), or set LLM_PROVIDER=fake")
    return values


def is_fake():
    return setting("LLM_PROVIDER", "fake").lower() == "fake"


def model_name():
    return "fake" if is_fake() else setting("LLM_MODEL")


def model_timeout():
    return float_setting("MODEL_TIMEOUT_SECONDS", 30)


def internal_secret():
    secret = setting("INTERNAL_SECRET")
    if len(secret) < 32:
        raise RuntimeError("INTERNAL_SECRET must be at least 32 characters")
    return secret


def secrets_match(given, expected):
    return hmac.compare_digest((given or "").encode(), (expected or "").encode())


def service_host():
    return setting("SERVICE_HOST", "127.0.0.1")


def data_dir():
    folder = Path(setting("ARCADE_DATA_DIR", str(ROOT / "data")))
    folder.mkdir(parents=True, exist_ok=True)
    return folder


try:
    from fastapi import Header, HTTPException

    def from_gateway(x_internal_secret: str = Header(default=""), x_player_id: str = Header(default="")):
        if not secrets_match(x_internal_secret, internal_secret()) or not x_player_id:
            raise HTTPException(403, "Only the gateway may call this.")
        PLAYER_ID.set(x_player_id)
        return x_player_id
except ImportError:
    pass
