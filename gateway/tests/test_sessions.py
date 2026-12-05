import base64
import json
import time

import jwt
import pytest

import config
import limits
import security
from conftest import login, new_client, register

SECRET = "test-secret-that-is-long-enough-for-hs256-signing-0123456789"


def session_cookie(client):
    return client.cookies.get(config.ACCESS_COOKIE)


def swap_cookie(client, value):
    client.cookies.clear()
    client.cookies.set(config.ACCESS_COOKIE, value, domain="testserver", path="/")


def test_sixth_wrong_password_gets_429_then_works_after_the_wait(client, monkeypatch):
    register(client)
    monkeypatch.setitem(config.LIMITS, "login", (5, 2))
    attacker = new_client()
    codes = [login(attacker, password=f"Wrong-Password-{i}").status_code for i in range(6)]
    assert codes == [401, 401, 401, 401, 401, 429]
    sixth = login(attacker, password="Wrong-Password-6")
    assert sixth.status_code == 429
    assert int(sixth.headers["Retry-After"]) >= 1
    assert "Try again in" in sixth.json()["error"]["message"]
    time.sleep(2.1)
    assert login(attacker).status_code == 200


def test_login_limit_counts_ip_and_email_together(client, monkeypatch):
    register(client)
    monkeypatch.setitem(config.LIMITS, "login", (2, 60))
    attacker = new_client()
    for _ in range(2):
        login(attacker, password="Wrong-Password-1")
    assert login(attacker, password="Wrong-Password-1").status_code == 429
    assert login(attacker, email="someone.else@example.com", password="Wrong-Password-1").status_code == 401


def test_register_limit_per_ip(client, monkeypatch):
    monkeypatch.setitem(config.LIMITS, "register", (2, 3600))
    assert register(new_client(), email="a1@example.com", username="aaa_1").status_code == 200
    assert register(new_client(), email="a2@example.com", username="aaa_2").status_code == 200
    blocked = register(new_client(), email="a3@example.com", username="aaa_3")
    assert blocked.status_code == 429 and "Retry-After" in blocked.headers


def test_forgot_limit(client, monkeypatch):
    for _ in range(3):
        assert client.post("/api/auth/forgot", json={"email": "x@example.com"}).status_code == 200
    assert client.post("/api/auth/forgot", json={"email": "x@example.com"}).status_code == 429


def test_client_sent_forwarded_for_is_not_trusted(client, monkeypatch):
    register(client)
    monkeypatch.setitem(config.LIMITS, "login", (2, 60))
    attacker = new_client()
    for i in range(3):
        response = attacker.post("/api/auth/login", json={"email": "ana@example.com", "password": "Wrong-Password-1"},
                                 headers={"X-Forwarded-For": f"10.0.0.{i}"})
    assert response.status_code == 429


def test_forwarded_for_is_trusted_from_our_own_proxy(client, monkeypatch):
    register(client)
    monkeypatch.setitem(config.LIMITS, "login", (2, 60))
    attacker = new_client()
    for i in range(3):
        response = attacker.post("/api/auth/login", json={"email": "ana@example.com", "password": "Wrong-Password-1"},
                                 headers={"X-Forwarded-For": f"10.0.0.{i}", "X-Proxy-Secret": "proxy-secret-for-tests-0123456789"})
    assert response.status_code == 401


def test_cookie_flags(client):
    response = register(client)
    cookies = response.headers.get_list("set-cookie")
    session = next(c for c in cookies if c.startswith(config.ACCESS_COOKIE))
    refresh = next(c for c in cookies if c.startswith(config.REFRESH_COOKIE))
    for cookie in (session, refresh):
        lowered = cookie.lower()
        assert "httponly" in lowered and "secure" in lowered and "samesite=lax" in lowered
    assert "path=/api/auth" in refresh.lower()


def test_token_claims_and_nothing_private_inside(client):
    register(client)
    token = session_cookie(client)
    header = json.loads(base64.urlsafe_b64decode(token.split(".")[0] + "=="))
    claims = jwt.decode(token, options={"verify_signature": False})
    assert header["alg"] == "HS256"
    assert {"sub", "iat", "exp", "jti", "role", "ver"} <= set(claims)
    assert claims["exp"] - claims["iat"] == config.ACCESS_MINUTES * 60
    assert "ana@example.com" not in json.dumps(claims) and "email" not in claims


def test_tampered_token_refused(client):
    register(client)
    token = session_cookie(client)
    head, body, signature = token.split(".")
    claims = json.loads(base64.urlsafe_b64decode(body + "=="))
    claims["sub"] = "999"
    forged = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=")
    swap_cookie(client, f"{head}.{forged}.{signature}")
    assert client.get("/api/me").status_code == 401


def test_none_algorithm_refused(client):
    register(client)
    claims = jwt.decode(session_cookie(client), options={"verify_signature": False})
    unsigned = jwt.encode(claims, key="", algorithm="none")
    swap_cookie(client, unsigned)
    assert client.get("/api/me").status_code == 401


def test_token_signed_with_another_secret_refused(client):
    register(client)
    claims = jwt.decode(session_cookie(client), options={"verify_signature": False})
    swap_cookie(client, jwt.encode(claims, "another-secret-of-enough-length-000000000000", "HS256"))
    assert client.get("/api/me").status_code == 401


def test_expired_token_refused(client):
    register(client)
    claims = jwt.decode(session_cookie(client), options={"verify_signature": False})
    claims.update(iat=int(time.time()) - 1300, exp=int(time.time()) - 300)
    swap_cookie(client, jwt.encode(claims, SECRET, "HS256"))
    assert client.get("/api/me").status_code == 401


def test_signed_out_token_is_refused_even_if_kept(client):
    register(client)
    kept = session_cookie(client)
    assert client.post("/api/auth/logout").status_code == 200
    thief = new_client()
    thief.cookies.set(config.ACCESS_COOKIE, kept)
    assert thief.get("/api/me").status_code == 401


def test_sign_out_everywhere(client):
    register(client)
    other = new_client()
    login(other)
    assert client.post("/api/auth/logout-all").status_code == 200
    assert other.get("/api/me").status_code == 401
    assert other.post("/api/auth/refresh").status_code == 401


def test_refresh_rotates_and_reuse_is_detected(client):
    register(client)
    old_refresh = client.cookies.get(config.REFRESH_COOKIE)
    assert client.post("/api/auth/refresh").status_code == 200
    new_refresh = client.cookies.get(config.REFRESH_COOKIE)
    assert new_refresh != old_refresh
    thief = new_client()
    thief.cookies.set(config.REFRESH_COOKIE, old_refresh, path="/api/auth")
    assert thief.post("/api/auth/refresh").status_code == 401
    assert client.post("/api/auth/refresh").status_code == 401


def test_deleted_player_token_refused(client):
    register(client)
    kept = session_cookie(client)
    client.post("/api/account/delete", json={"password": "Correct-Horse-42"})
    other = new_client()
    other.cookies.set(config.ACCESS_COOKIE, kept)
    assert other.get("/api/me").status_code == 401


@pytest.mark.parametrize("path", ["/api/games/mystery/games", "/api/games/kitchen/orders", "/api/games/quiz/games",
                                  "/api/games/mystery/case", "/api/leaderboard/quiz", "/api/me"])
def test_signed_out_calls_get_401(client, path):
    method = client.post if path.endswith(("games", "orders")) else client.get
    response = method(path, json={}) if method == client.post else method(path)
    assert response.status_code == 401


def test_short_jwt_secret_refused(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "too-short")
    with pytest.raises(RuntimeError):
        security.jwt_secret()


def test_other_site_post_refused(client):
    response = client.post("/api/auth/login", json={"email": "a@example.com", "password": "x" * 10},
                           headers={"Origin": "https://evil.example"})
    assert response.status_code == 403


def test_form_posts_refused(client):
    response = client.post("/api/auth/login", content="email=a&password=b",
                           headers={"Content-Type": "application/x-www-form-urlencoded"})
    assert response.status_code == 415


def test_daily_model_budget(monkeypatch):
    monkeypatch.setattr(config, "DAILY_MODEL_ACTIONS", 2)
    limits.take_daily_model_action("AR-TEST0001")
    limits.take_daily_model_action("AR-TEST0001")
    with pytest.raises(Exception) as error:
        limits.take_daily_model_action("AR-TEST0001")
    assert error.value.status_code == 429


def test_daily_token_budget(monkeypatch):
    monkeypatch.setattr(config, "DAILY_MODEL_TOKENS", 100)
    limits.add_tokens("AR-TEST0002", 150)
    with pytest.raises(Exception) as error:
        limits.take_daily_model_action("AR-TEST0002")
    assert error.value.status_code == 429


def test_query_strings_are_refused(client):
    register(client)
    assert client.get("/api/me?token=abc").status_code == 400
    assert client.post("/api/auth/login?email=a@b.c&password=secret123456", json={}).status_code == 400
