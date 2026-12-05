from pathlib import Path

from arcade import int_setting, setting

DATA = Path(__file__).parent / "data"

MIN_PASSWORD = 10
MAX_PASSWORD = 256
USERNAME_PATTERN = r"[A-Za-z0-9_]{3,20}"
RESERVED_NAMES = {"admin", "administrator", "root", "moderator", "mod", "system", "support", "staff", "gateway",
                  "arcade", "api", "null", "undefined", "anonymous", "owner", "security", "help"}
BLOCKED_NAME_PARTS = {line.strip() for line in (DATA / "blocked_name_parts.txt").read_text(encoding="utf-8").splitlines()
                      if line.strip() and not line.startswith("#")}
COMMON_PASSWORDS = {line.strip().lower() for line in (DATA / "common_passwords.txt").read_text(encoding="utf-8").splitlines()
                    if line.strip() and not line.startswith("#")}
RESET_MINUTES = 30
SITE_URL = setting("SITE_URL", "https://arcade.localhost")
GAME_ID_PREFIX = "AR-"

ACCESS_MINUTES = int_setting("ACCESS_MINUTES", 15)
REFRESH_DAYS = int_setting("REFRESH_DAYS", 7)
JWT_ALGORITHM = "HS256"
ACCESS_COOKIE = "arcade_session"
REFRESH_COOKIE = "arcade_refresh"
REFRESH_PATH = "/api/auth"

LIMITS = {
    "login": (5, 900),
    "login_ip": (30, 900),
    "register": (10, 3600),
    "forgot": (3, 3600),
    "reset": (10, 3600),
    "refresh": (60, 3600),
    "account": (10, 3600),
    "action": (30, 60),
    "new_game": (10, 3600),
    "read": (120, 60),
    "board": (60, 60),
}
DAILY_MODEL_ACTIONS = int_setting("DAILY_MODEL_ACTIONS", 300)
DAILY_MODEL_TOKENS = int_setting("DAILY_MODEL_TOKENS", 400000)
