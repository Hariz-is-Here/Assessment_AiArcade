import hashlib
import secrets
import time
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, Request
from sqlalchemy import delete, update

import config
import logs
from arcade import PLAYER_ID, flag, setting
from db import RefreshToken, RevokedToken, User, aware, get_db, now

SIGN_IN_AGAIN = "Please sign in again."


def jwt_secret():
    secret = setting("JWT_SECRET")
    if len(secret.encode()) < 32:
        raise RuntimeError("JWT_SECRET must be at least 32 random bytes. Make one with: python -c \"import secrets; print(secrets.token_urlsafe(48))\"")
    return secret


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def make_access_token(user):
    issued = int(time.time())
    claims = {"sub": str(user.id), "iat": issued, "exp": issued + config.ACCESS_MINUTES * 60,
              "jti": uuid.uuid4().hex, "role": user.role, "ver": user.token_version}
    return jwt.encode(claims, jwt_secret(), algorithm=config.JWT_ALGORITHM)


def read_token(token):
    try:
        return jwt.decode(token, jwt_secret(), algorithms=[config.JWT_ALGORITHM],
                          options={"require": ["exp", "iat", "sub", "jti"]})
    except jwt.InvalidTokenError as error:
        logs.log_event("WARNING", "token_rejected", reason=type(error).__name__)
        raise HTTPException(401, SIGN_IN_AGAIN)


def make_refresh_token(db, user, family=None):
    token = secrets.token_urlsafe(32)
    db.add(RefreshToken(token_hash=digest(token), user_id=user.id, family=family or uuid.uuid4().hex,
                        expires_at=now() + timedelta(days=config.REFRESH_DAYS)))
    db.commit()
    return token


def revoke_family(db, family):
    db.execute(update(RefreshToken).where(RefreshToken.family == family, RefreshToken.revoked_at.is_(None))
               .values(revoked_at=now()))
    db.commit()


def rotate_refresh_token(db, token):
    row = db.get(RefreshToken, digest(token or ""))
    if row is None or row.revoked_at is not None or aware(row.expires_at) < now():
        raise HTTPException(401, SIGN_IN_AGAIN)
    user = db.get(User, row.user_id)
    if row.used_at is not None:
        revoke_family(db, row.family)
        logs.log_event("WARNING", "refresh_reuse_detected", player_id=user.game_id if user else None)
        raise HTTPException(401, SIGN_IN_AGAIN)
    row.used_at = now()
    db.commit()
    return user, make_refresh_token(db, user, row.family)


def revoke_player(db, user_id):
    db.execute(update(User).where(User.id == user_id).values(token_version=User.token_version + 1))
    db.execute(update(RefreshToken).where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
               .values(revoked_at=now()))
    db.commit()


def revoke_session(db, claims, refresh_token):
    if claims:
        expires = datetime.fromtimestamp(claims["exp"], timezone.utc)
        if not db.get(RevokedToken, claims["jti"]):
            db.add(RevokedToken(jti=claims["jti"], expires_at=expires))
    if refresh_token:
        row = db.get(RefreshToken, digest(refresh_token))
        if row:
            db.commit()
            revoke_family(db, row.family)
    db.execute(delete(RevokedToken).where(RevokedToken.expires_at < now()))
    db.commit()


def claims_from(request):
    token = request.cookies.get(config.ACCESS_COOKIE, "")
    if not token:
        return None
    try:
        return read_token(token)
    except HTTPException:
        return None


def current_player(request: Request, db=Depends(get_db)):
    token = request.cookies.get(config.ACCESS_COOKIE, "")
    if not token:
        raise HTTPException(401, "Please sign in first.")
    claims = read_token(token)
    if db.get(RevokedToken, claims["jti"]):
        raise HTTPException(401, SIGN_IN_AGAIN)
    try:
        user = db.get(User, int(claims["sub"]))
    except (TypeError, ValueError):
        raise HTTPException(401, SIGN_IN_AGAIN)
    if user is None or user.token_version != claims.get("ver"):
        raise HTTPException(401, SIGN_IN_AGAIN)
    request.state.claims = claims
    request.state.player = user.game_id
    PLAYER_ID.set(user.game_id)
    return user


def cookie_options():
    return {"httponly": True, "secure": flag("COOKIE_SECURE", True), "samesite": "lax"}


def set_session_cookies(response, user, refresh_token):
    response.set_cookie(config.ACCESS_COOKIE, make_access_token(user), max_age=config.ACCESS_MINUTES * 60, path="/",
                        **cookie_options())
    response.set_cookie(config.REFRESH_COOKIE, refresh_token, max_age=config.REFRESH_DAYS * 86400,
                        path=config.REFRESH_PATH, **cookie_options())


def clear_session_cookies(response):
    response.delete_cookie(config.ACCESS_COOKIE, path="/", **cookie_options())
    response.delete_cookie(config.REFRESH_COOKIE, path=config.REFRESH_PATH, **cookie_options())
