import hashlib
import re
import secrets
from datetime import timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from email_validator import EmailNotValidError, validate_email
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

import config
import logs
import mailer
import security
from db import ResetToken, User, aware, now

hasher = PasswordHasher()
DUMMY_HASH = hasher.hash(secrets.token_urlsafe(16))
GAME_ID_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
SIGN_IN_FAILED = "Email or password is wrong."
RESET_SENT = "If that email has an account, a link is on its way."


class AccountError(Exception):
    def __init__(self, message, status=400, field=None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.field = field


def clean_email(email):
    try:
        return validate_email((email or "").strip(), check_deliverability=False).normalized.lower()
    except EmailNotValidError:
        raise AccountError("Type a real email address.", field="email")


def check_username(username):
    username = (username or "").strip()
    if not re.fullmatch(config.USERNAME_PATTERN, username):
        raise AccountError("Username must be 3 to 20 letters, numbers or underscores.", field="username")
    lowered = username.lower()
    if lowered in config.RESERVED_NAMES:
        raise AccountError("That username is reserved. Pick another one.", field="username")
    if any(part in lowered for part in config.BLOCKED_NAME_PARTS):
        raise AccountError("That username is not allowed. Pick another one.", field="username")
    return username


def check_password(password, email, username):
    if not isinstance(password, str) or len(password) < config.MIN_PASSWORD:
        raise AccountError(f"Password must be at least {config.MIN_PASSWORD} characters.", field="password")
    if len(password) > config.MAX_PASSWORD:
        raise AccountError(f"Password must be at most {config.MAX_PASSWORD} characters.", field="password")
    lowered = password.lower()
    if lowered in config.COMMON_PASSWORDS:
        raise AccountError("That password is on the list of common passwords. Pick a less obvious one.", field="password")
    if lowered == (email or "").lower() or lowered == (username or "").lower():
        raise AccountError("Password must not be the same as your email or username.", field="password")
    if len(set(password)) < 4:
        raise AccountError("Password needs more variety than that.", field="password")
    return password


def rules():
    return {"min_password": config.MIN_PASSWORD, "max_password": config.MAX_PASSWORD,
            "username_pattern": config.USERNAME_PATTERN,
            "password_rules": [f"At least {config.MIN_PASSWORD} characters, at most {config.MAX_PASSWORD}",
                               "Not the same as your email or username",
                               "Not a common password such as password123"]}


def hash_password(password):
    return hasher.hash(password)


def verify(stored, password):
    try:
        return hasher.verify(stored, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def new_game_id(db):
    while True:
        candidate = config.GAME_ID_PREFIX + "".join(secrets.choice(GAME_ID_ALPHABET) for _ in range(8))
        if not db.scalar(select(User.id).where(User.game_id == candidate)):
            return candidate


def public_user(user):
    return {"username": user.username, "game_id": user.game_id, "email": user.email,
            "created_at": aware(user.created_at).isoformat(timespec="seconds")}


def find_by_email(db, email):
    return db.scalar(select(User).where(func.lower(User.email) == email.lower()))


def register(db, email, username, password, again):
    email = clean_email(email)
    username = check_username(username)
    check_password(password, email, username)
    if password != again:
        raise AccountError("The two passwords do not match.", field="password_again")
    if db.scalar(select(User.id).where(func.lower(User.username) == username.lower())):
        raise AccountError("That username is taken. Pick another one.", 409, field="username")
    user = User(email=email, username=username, game_id=new_game_id(db), password_hash=hash_password(password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AccountError("That email or username is taken.", 409)
    logs.log_event("INFO", "account_created", player_id=user.game_id)
    return user


def login(db, email, password):
    try:
        email = clean_email(email)
    except AccountError:
        verify(DUMMY_HASH, password or "")
        raise AccountError(SIGN_IN_FAILED, 401)
    user = find_by_email(db, email)
    if user is None:
        verify(DUMMY_HASH, password or "")
        raise AccountError(SIGN_IN_FAILED, 401)
    if not verify(user.password_hash, password or ""):
        raise AccountError(SIGN_IN_FAILED, 401)
    if hasher.check_needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
        db.commit()
    return user


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def request_reset(db, email):
    try:
        email = clean_email(email)
    except AccountError:
        return RESET_SENT
    user = find_by_email(db, email)
    if user is None:
        return RESET_SENT
    token = secrets.token_urlsafe(32)
    db.add(ResetToken(token_hash=digest(token), user_id=user.id,
                      expires_at=now() + timedelta(minutes=config.RESET_MINUTES)))
    db.commit()
    mailer.send_reset(user.email, user.username, f"{config.SITE_URL}/reset-password#token={token}")
    logs.log_event("INFO", "reset_requested", player_id=user.game_id)
    return RESET_SENT


def reset_password(db, token, new_password, again=None):
    row = db.get(ResetToken, digest(token or ""))
    if row is None or row.used_at is not None or aware(row.expires_at) < now():
        raise AccountError("That reset link is not valid any more. Ask for a new one.", 400)
    user = db.get(User, row.user_id)
    check_password(new_password, user.email, user.username)
    if again is not None and again != new_password:
        raise AccountError("The two passwords do not match.", field="password_again")
    user.password_hash = hash_password(new_password)
    row.used_at = now()
    db.commit()
    security.revoke_player(db, user.id)
    logs.log_event("INFO", "password_reset", player_id=user.game_id)
    return user


def require_password(user, password):
    if not verify(user.password_hash, password or ""):
        raise AccountError("Your current password is wrong.", 403, field="current_password")


def change_password(db, user, current, new_password, again):
    require_password(user, current)
    check_password(new_password, user.email, user.username)
    if new_password != again:
        raise AccountError("The two passwords do not match.", field="password_again")
    user.password_hash = hash_password(new_password)
    db.commit()
    security.revoke_player(db, user.id)
    return user


def change_username(db, user, current, username):
    require_password(user, current)
    username = check_username(username)
    taken = db.scalar(select(User.id).where(func.lower(User.username) == username.lower(), User.id != user.id))
    if taken:
        raise AccountError("That username is taken. Pick another one.", 409, field="username")
    user.username = username
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AccountError("That username is taken. Pick another one.", 409, field="username")
    return user


def delete_account(db, user, password):
    require_password(user, password)
    game_id = user.game_id
    db.delete(user)
    db.commit()
    logs.log_event("INFO", "account_deleted", player_id=game_id)
    return game_id
