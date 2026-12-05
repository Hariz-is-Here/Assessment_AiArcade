import paths  # noqa: F401

import json
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

import accounts
import config
import limits
import logs
import mailer
import proxy
import results
import security
from arcade import PLAYER_ID, REQUEST_ID, internal_secret, secrets_match, setting
from db import SessionLocal, create_tables, get_db
from service import error_body

logs.setup("gateway")
MAX_BODY = 16 * 1024
ALLOWED_ORIGINS = {origin.strip().rstrip("/") for origin in setting(
    "ALLOWED_ORIGINS", "http://localhost:3100,http://127.0.0.1:3100,https://arcade.localhost").split(",") if origin.strip()}
FRONTEND_DIR = setting("FRONTEND_DIR", "")


@asynccontextmanager
async def lifespan(app):
    security.jwt_secret()
    internal_secret()
    create_tables()
    yield
    await proxy.close()


app = FastAPI(title="AI Arcade gateway", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)


def client_ip(request: Request):
    peer = request.client.host if request.client else "unknown"
    proxy_secret = setting("PROXY_SECRET", "")
    if proxy_secret and secrets_match(request.headers.get("x-proxy-secret", ""), proxy_secret):
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            return forwarded.split(",")[-1].strip()[:64]
    return peer


SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cross-Origin-Opener-Policy": "same-origin",
}
API_CSP = "default-src 'none'; frame-ancestors 'none'"
PAGE_CSP = ("default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; font-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; "
            "base-uri 'self'; form-action 'self'")


@app.middleware("http")
async def front_door(request: Request, call_next):
    REQUEST_ID.set(logs.new_request_id())
    PLAYER_ID.set("")
    request.state.ip = client_ip(request)
    started = time.time()
    api = request.url.path.startswith("/api/")
    if api and request.url.query:
        logs.log_event("WARNING", "query_string_rejected", path=request.url.path)
        response = JSONResponse(error_body(400, "Addresses with ? are not used here. Send data in the body."), 400)
        return finish(request, response, started, api)
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        origin = request.headers.get("origin", "").rstrip("/")
        if origin and origin not in ALLOWED_ORIGINS:
            logs.log_event("WARNING", "origin_rejected", path=request.url.path)
            response = JSONResponse(error_body(403, "This request came from another site."), 403)
            return finish(request, response, started, api)
        if api and request.headers.get("content-type", "").split(";")[0].strip() not in ("application/json", ""):
            response = JSONResponse(error_body(415, "Send JSON.", "bad_request"), 415)
            return finish(request, response, started, api)
        size = int(request.headers.get("content-length") or 0)
        if size > MAX_BODY:
            response = JSONResponse(error_body(413, "That is too much text."), 413)
            return finish(request, response, started, api)
    response = await call_next(request)
    return finish(request, response, started, api)


def finish(request, response, started, api):
    for name, value in SECURITY_HEADERS.items():
        response.headers.setdefault(name, value)
    response.headers["X-Request-ID"] = REQUEST_ID.get()
    if api:
        response.headers["Cache-Control"] = "no-store"
        response.headers.setdefault("Content-Security-Policy", API_CSP)
    else:
        response.headers.setdefault("Content-Security-Policy", PAGE_CSP)
    if api:
        logs.log_event("INFO" if response.status_code < 500 else "ERROR", "request", method=request.method,
                       player_id=getattr(request.state, "player", None),
                       path=request.url.path, status=response.status_code,
                       latency_ms=int((time.time() - started) * 1000),
                       outcome="ok" if response.status_code < 400 else ("limited" if response.status_code == 429 else "rejected"))
    return response


@app.exception_handler(HTTPException)
async def http_error(request, error: HTTPException):
    message = error.detail if isinstance(error.detail, str) else "Request refused."
    return JSONResponse(error_body(error.status_code, message, getattr(error, "code", None)), error.status_code,
                        headers=getattr(error, "headers", None))


@app.exception_handler(accounts.AccountError)
async def account_error(request, error: accounts.AccountError):
    if error.status != 401:
        logs.log_event("WARNING", "input_rejected", path=request.url.path, field=error.field)
    body = error_body(error.status, error.message)
    if error.field:
        body["error"]["field"] = error.field
    return JSONResponse(body, error.status)


@app.exception_handler(RequestValidationError)
async def validation_error(request, error):
    logs.log_event("WARNING", "input_rejected", path=request.url.path, reason="shape")
    return JSONResponse(error_body(422, "Some of what you sent is missing or not in the right shape."), 422)


@app.exception_handler(Exception)
async def crash(request, error):
    logs.log_event("ERROR", "crash", path=request.url.path, error=type(error).__name__)
    return JSONResponse(error_body(500, "Something went wrong. Try again in a moment."), 500)


class RegisterBody(BaseModel):
    email: str = Field(max_length=320)
    username: str = Field(max_length=64)
    password: str = Field(max_length=1024)
    password_again: str = Field(max_length=1024)


class LoginBody(BaseModel):
    email: str = Field(max_length=320)
    password: str = Field(max_length=1024)


class ForgotBody(BaseModel):
    email: str = Field(max_length=320)


class ResetBody(BaseModel):
    token: str = Field(max_length=200)
    password: str = Field(max_length=1024)
    password_again: str = Field(max_length=1024)


class PasswordBody(BaseModel):
    current_password: str = Field(max_length=1024)
    new_password: str = Field(max_length=1024)
    password_again: str = Field(max_length=1024)


class UsernameBody(BaseModel):
    current_password: str = Field(max_length=1024)
    username: str = Field(max_length=64)


class DeleteBody(BaseModel):
    password: str = Field(max_length=1024)


def signed_in(response, db, user, message=None):
    security.set_session_cookies(response, user, security.make_refresh_token(db, user))
    return {"user": accounts.public_user(user), **({"message": message} if message else {})}


@app.get("/api/health")
async def health():
    return {"ok": True, "games": await proxy.health()}


@app.get("/api/config")
def site_config():
    return {"reset_enabled": mailer.reset_enabled(), "rules": accounts.rules(), "games": results.GAMES}


@app.post("/api/auth/register")
def register(body: RegisterBody, request: Request, response: Response, db=Depends(get_db)):
    limits.take("register", request.state.ip)
    user = accounts.register(db, body.email, body.username, body.password, body.password_again)
    PLAYER_ID.set(user.game_id)
    request.state.player = user.game_id
    return signed_in(response, db, user, "Welcome to the arcade!")


@app.post("/api/auth/login")
def login(body: LoginBody, request: Request, response: Response, db=Depends(get_db)):
    who = f"{request.state.ip}|{body.email.strip().lower()}"
    limits.check("login", who)
    limits.check("login_ip", request.state.ip)
    try:
        user = accounts.login(db, body.email, body.password)
    except accounts.AccountError:
        limits.hit("login", who)
        limits.hit("login_ip", request.state.ip)
        logs.log_event("WARNING", "login_failed")
        raise
    limits.clear("login", who)
    PLAYER_ID.set(user.game_id)
    request.state.player = user.game_id
    logs.log_event("INFO", "login_ok")
    return signed_in(response, db, user)


@app.post("/api/auth/logout")
def logout(request: Request, response: Response, db=Depends(get_db)):
    security.revoke_session(db, security.claims_from(request), request.cookies.get(config.REFRESH_COOKIE))
    security.clear_session_cookies(response)
    return {"message": "You are signed out."}


@app.post("/api/auth/logout-all")
def logout_all(response: Response, user=Depends(security.current_player), db=Depends(get_db)):
    security.revoke_player(db, user.id)
    security.clear_session_cookies(response)
    logs.log_event("INFO", "logout_everywhere")
    return {"message": "You are signed out on every device."}


@app.post("/api/auth/refresh")
def refresh(request: Request, response: Response, db=Depends(get_db)):
    limits.take("refresh", request.state.ip)
    user, new_refresh = security.rotate_refresh_token(db, request.cookies.get(config.REFRESH_COOKIE, ""))
    if user is None:
        raise HTTPException(401, security.SIGN_IN_AGAIN)
    security.set_session_cookies(response, user, new_refresh)
    return {"user": accounts.public_user(user)}


@app.post("/api/auth/forgot")
def forgot(body: ForgotBody, request: Request, db=Depends(get_db)):
    if not mailer.reset_enabled():
        raise HTTPException(503, "Password reset is off on this computer.")
    limits.take("forgot", f"{request.state.ip}|{body.email.strip().lower()}")
    return {"message": accounts.request_reset(db, body.email)}


@app.post("/api/auth/reset")
def reset(body: ResetBody, request: Request, db=Depends(get_db)):
    limits.take("reset", request.state.ip)
    accounts.reset_password(db, body.token, body.password, body.password_again)
    return {"message": "Your password is changed. Sign in with the new one. Every old session was signed out."}


@app.get("/api/me")
def me(user=Depends(security.current_player)):
    return {"user": accounts.public_user(user)}


@app.post("/api/account/password")
def change_password(body: PasswordBody, response: Response, user=Depends(security.current_player), db=Depends(get_db)):
    limits.take("account", user.game_id)
    user = accounts.change_password(db, user, body.current_password, body.new_password, body.password_again)
    db.refresh(user)
    return signed_in(response, db, user, "Password changed. Other devices were signed out.")


@app.post("/api/account/username")
def change_username(body: UsernameBody, user=Depends(security.current_player), db=Depends(get_db)):
    limits.take("account", user.game_id)
    user = accounts.change_username(db, user, body.current_password, body.username)
    results.clear_cache()
    return {"user": accounts.public_user(user), "message": "Username changed."}


@app.post("/api/account/delete")
async def delete_account(body: DeleteBody, response: Response, user=Depends(security.current_player), db=Depends(get_db)):
    limits.take("account", user.game_id)
    game_id = accounts.delete_account(db, user, body.password)
    results.clear_cache()
    await proxy.forget_player(game_id)
    security.clear_session_cookies(response)
    return {"message": "Your account and your results are deleted."}


@app.get("/api/leaderboard/{game}")
def leaderboard(game: str, user=Depends(security.current_player), db=Depends(get_db)):
    if game not in results.GAMES:
        raise HTTPException(404, "There is no such game.")
    limits.take("board", user.game_id)
    return results.board(db, game, user.id)


def use_meta(meta, game, user_id, player_id):
    if not isinstance(meta, dict):
        return
    tokens = meta.get("tokens") or {}
    limits.add_tokens(player_id, int(tokens.get("input", 0)) + int(tokens.get("output", 0)))
    result = meta.get("result")
    if isinstance(result, dict) and result.get("game_ref"):
        with SessionLocal() as db:
            results.record_result(db, user_id, game, result["game_ref"], result.get("outcome", ""),
                                  result.get("points", 0), result.get("effort", 0))


def clean_error(status, payload):
    error = payload.get("error") if isinstance(payload, dict) else None
    if isinstance(error, dict) and isinstance(error.get("message"), str):
        return error_body(status, error["message"][:300], str(error.get("code", ""))[:40] or None)
    return error_body(status, "The game could not do that. Try again.")


@app.api_route("/api/games/{game}/{path:path}", methods=["GET", "POST"])
async def play(game: str, path: str, request: Request, user=Depends(security.current_player)):
    tags = proxy.allowed(game, path, request.method)
    if tags is None:
        raise HTTPException(404, "There is nothing here.")
    player_id = user.game_id
    if "read" in tags:
        limits.take("read", player_id)
    if "new_game" in tags:
        limits.take("new_game", player_id)
    if "action" in tags:
        limits.take("action", player_id)
    if "model" in tags:
        limits.take_daily_model_action(player_id)
    body = {}
    if request.method == "POST":
        raw = await request.body()
        if len(raw) > MAX_BODY:
            raise HTTPException(413, "That is too much text.")
        try:
            body = json.loads(raw or b"{}")
        except json.JSONDecodeError:
            raise HTTPException(400, "Send JSON.")
        if not isinstance(body, dict):
            raise HTTPException(400, "Send a JSON object.")
    upstream = await proxy.forward(game, path, request.method, player_id, body)
    user_id = user.id
    if upstream.headers.get("content-type", "").startswith("application/x-ndjson") and upstream.status_code == 200:
        async def relay():
            try:
                async for line in upstream.aiter_lines():
                    if not line.strip():
                        continue
                    try:
                        item = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if item.get("type") == "_meta":
                        use_meta(item.get("meta"), game, user_id, player_id)
                        continue
                    yield json.dumps(item) + "\n"
            finally:
                await upstream.aclose()
        return StreamingResponse(relay(), media_type="application/x-ndjson",
                                 headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})
    raw = await upstream.aread()
    await upstream.aclose()
    try:
        payload = json.loads(raw or b"{}")
    except json.JSONDecodeError:
        payload = {}
    if upstream.status_code >= 400:
        if upstream.status_code == 403:
            logs.log_event("ERROR", "internal_secret_mismatch", game=game)
            return JSONResponse(error_body(502, "The game refused the gateway. Check INTERNAL_SECRET."), 502)
        return JSONResponse(clean_error(upstream.status_code, payload), upstream.status_code)
    if isinstance(payload, dict):
        use_meta(payload.pop("_meta", None), game, user_id, player_id)
    return JSONResponse(payload)


@app.api_route("/api/{rest:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
def unknown_api(rest: str):
    raise HTTPException(404, "There is nothing here.")


if FRONTEND_DIR and Path(FRONTEND_DIR).is_dir():
    PAGES = Path(FRONTEND_DIR).resolve()

    @app.get("/{rest:path}")
    def page(rest: str):
        target = (PAGES / rest).resolve()
        if rest and target.is_file() and PAGES in target.parents:
            return FileResponse(target)
        if rest and (target / "index.html").is_file() and PAGES in (target / "index.html").parents:
            return FileResponse(target / "index.html")
        fallback = PAGES / "200.html"
        return FileResponse(fallback if fallback.is_file() else PAGES / "index.html")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=setting("GATEWAY_HOST", "127.0.0.1"), port=int(setting("GATEWAY_PORT", "8300")),
                proxy_headers=False, server_header=False)
