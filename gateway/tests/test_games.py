import json
import re

import httpx
import pytest

import mailer
import proxy
from conftest import PASSWORD, new_client, register

SECRETS = ["argon2", "internal-secret-for-tests", "test-secret-that-is-long-enough", "proxy-secret-for-tests",
           "Traceback", "token_hash", "password_hash", PASSWORD]
CALLS = []


def fake_games(request: httpx.Request):
    CALLS.append(request)
    path = request.url.path
    body = json.loads(request.content or b"{}")
    if request.url.host == "kitchen.test" and path == "/orders":
        return httpx.Response(200, json={"id": "job12345678", "status": "running"})
    if path == "/games":
        return httpx.Response(200, json={"id": "game12345678", "status": "playing",
                                         "_meta": {"tokens": {"input": 10, "output": 5}}})
    if path.endswith("/confirm") or path.endswith("/answer") or path.startswith("/orders/"):
        game_ref = body.get("ref", "game12345678") if request.method == "POST" else "job12345678"
        outcome = {"mystery.test": "won", "kitchen.test": "served", "quiz.test": "finished"}[request.url.host]
        return httpx.Response(200, json={"id": game_ref, "status": "finished",
                                         "_meta": {"tokens": {"input": 3, "output": 2},
                                                   "result": {"game_ref": game_ref, "outcome": outcome,
                                                              "points": body.get("points", 7), "effort": 2}}})
    if path.endswith("/ask"):
        lines = [{"type": "token", "text": "Hello "}, {"type": "token", "text": "detective."},
                 {"type": "_meta", "meta": {"tokens": {"input": 9, "output": 3}}}, {"type": "done", "game": {"id": "g"}}]
        return httpx.Response(200, content="\n".join(json.dumps(x) for x in lines).encode(),
                              headers={"content-type": "application/x-ndjson"})
    if path.endswith("/boom"):
        return httpx.Response(500, text="Traceback (most recent call last): secret stuff")
    return httpx.Response(404, json={"error": {"code": "not_found", "message": "There is no such game."}})


@pytest.fixture(autouse=True)
def mock_games(monkeypatch):
    CALLS.clear()
    monkeypatch.setattr(proxy, "TRANSPORT", httpx.MockTransport(fake_games))
    monkeypatch.setattr(proxy, "_client", None)


def player(name):
    client = new_client()
    assert register(client, email=f"{name}@example.com", username=name).status_code == 200
    return client


def finish(client, game, ref, points=7):
    paths = {"mystery": "/api/games/mystery/games/{ref}/confirm", "quiz": "/api/games/quiz/games/{ref}/answer"}
    if game == "kitchen":
        return client.get(f"/api/games/kitchen/orders/{ref}")
    return client.post(paths[game].format(ref=ref), json={"ref": ref, "points": points})


def test_gateway_adds_internal_secret_player_and_request_id():
    ana = player("ana_one")
    response = ana.post("/api/games/mystery/games", json={})
    assert response.status_code == 200
    sent = CALLS[-1]
    assert sent.headers["x-internal-secret"] == "internal-secret-for-tests-0123456789-abcdefghijkl"
    assert re.fullmatch(r"AR-[A-Z2-9]{8}", sent.headers["x-player-id"])
    assert sent.headers["x-request-id"].startswith("req_")
    assert "_meta" not in response.json()


def test_disallowed_paths_are_404_and_never_forwarded():
    ana = player("ana_two")
    for method, path in [("POST", "/api/games/mystery/internal/forget"), ("POST", "/api/games/quiz/results"),
                         ("GET", "/api/games/mystery/../gateway"), ("POST", "/api/games/chess/games"),
                         ("POST", "/api/leaderboard/quiz"), ("POST", "/api/results"),
                         ("GET", "/api/games/kitchen/orders/short")]:
        before = len(CALLS)
        response = ana.request(method, path, json={})
        assert response.status_code in (404, 405)
        assert len(CALLS) == before


def test_saved_game_can_be_resumed_after_a_refresh():
    ana = player("ana_resume")
    assert ana.get("/api/games/mystery/games/latest").status_code in (200, 404)
    assert CALLS[-1].url.path == "/games/latest"
    ana.get("/api/games/quiz/games/latest")
    assert CALLS[-1].url.path == "/games/latest"


def test_page_cannot_post_a_score():
    ana = player("ana_three")
    for path in ["/api/leaderboard/quiz", "/api/results", "/api/games/quiz/results", "/api/games/quiz/score"]:
        assert ana.post(path, json={"points": 9999}).status_code in (404, 405)
    assert ana.get("/api/leaderboard/quiz").json()["top"] == []


def test_each_game_has_its_own_board_and_a_result_counts_once():
    ana, ben, cai = player("ana_four"), player("ben_four"), player("cai_four")
    finish(ana, "mystery", "mys-0000001")
    finish(ana, "mystery", "mys-0000001")
    finish(ben, "kitchen", "job12345678")
    finish(cai, "quiz", "quiz-000001", points=40)
    mystery = ana.get("/api/leaderboard/mystery").json()
    kitchen = ana.get("/api/leaderboard/kitchen").json()
    quiz = ana.get("/api/leaderboard/quiz").json()
    assert [row["username"] for row in mystery["top"]] == ["ana_four"]
    assert mystery["top"][0]["primary"] == 1
    assert [row["username"] for row in kitchen["top"]] == ["ben_four"]
    assert [row["username"] for row in quiz["top"]] == ["cai_four"] and quiz["top"][0]["primary"] == 40
    assert mystery["you"]["rank"] == 1 and kitchen["you"] is None


def test_board_shows_username_and_game_id_only():
    ana = player("ana_five")
    finish(ana, "quiz", "quiz-000002")
    row = ana.get("/api/leaderboard/quiz").json()["top"][0]
    assert set(row) == {"rank", "username", "game_id", "primary", "secondary"}
    assert "example.com" not in json.dumps(row)


def test_own_rank_shown_outside_top_ten(monkeypatch):
    import config
    monkeypatch.setitem(config.LIMITS, "register", (50, 3600))
    players = [player(f"p{i:02d}_six") for i in range(12)]
    for index, client in enumerate(players):
        finish(client, "quiz", f"quiz-6-{index:04d}", points=100 - index)
    last = players[-1].get("/api/leaderboard/quiz").json()
    assert len(last["top"]) == 10
    assert last["you"]["rank"] == 12


def test_deleting_account_removes_player_from_every_board():
    ana, ben = player("ana_seven"), player("ben_seven")
    finish(ana, "quiz", "quiz-7-0001")
    finish(ana, "mystery", "mys-7-0001")
    ana.post("/api/account/delete", json={"password": PASSWORD})
    assert any(call.url.path == "/internal/forget" for call in CALLS)
    for game in ("quiz", "mystery", "kitchen"):
        assert all(row["username"] != "ana_seven" for row in ben.get(f"/api/leaderboard/{game}").json()["top"])


def test_streaming_passes_tokens_and_hides_meta():
    ana = player("ana_eight")
    response = ana.post("/api/games/mystery/games/game12345678/ask", json={"suspect": "s1", "question": "Where were you?"})
    lines = [json.loads(line) for line in response.text.splitlines() if line.strip()]
    assert [line["type"] for line in lines] == ["token", "token", "done"]


def test_game_errors_use_one_shape_and_hide_internals(monkeypatch):
    ana = player("ana_nine")
    monkeypatch.setitem(proxy.ALLOWED_PATHS, "quiz", proxy.ALLOWED_PATHS["quiz"] + [("GET", "boom", {"read"})])
    monkeypatch.setitem(proxy.PATTERNS, "quiz", proxy.PATTERNS["quiz"] + [("GET", re.compile("^boom$"), {"read"})])
    response = ana.get("/api/games/quiz/boom")
    assert response.status_code == 500
    assert set(response.json()) == {"error"} and "Traceback" not in response.text


def test_offline_game_gives_a_friendly_message(monkeypatch):
    ana = player("ana_ten")
    def offline(request):
        raise httpx.ConnectError("refused")
    monkeypatch.setattr(proxy, "TRANSPORT", httpx.MockTransport(offline))
    monkeypatch.setattr(proxy, "_client", None)
    response = ana.post("/api/games/quiz/games", json={"topic": "Science"})
    assert response.status_code == 503
    assert "not running" in response.json()["error"]["message"]
    assert ana.get("/api/me").status_code == 200


def test_action_limit_per_player(monkeypatch):
    import config
    monkeypatch.setitem(config.LIMITS, "action", (2, 60))
    ana = player("ana_eleven")
    codes = [ana.post("/api/games/mystery/games/game12345678/accuse", json={}).status_code for _ in range(3)]
    assert codes[-1] == 429


def test_new_game_limit_per_player(monkeypatch):
    import config
    monkeypatch.setitem(config.LIMITS, "new_game", (2, 3600))
    ana = player("ana_twelve")
    codes = [ana.post("/api/games/quiz/games", json={}).status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def test_every_response_is_free_of_secrets():
    seen = []
    client = new_client()
    seen.append(register(client, email="scan@example.com", username="scan_me"))
    seen.append(client.get("/api/me"))
    seen.append(client.get("/api/config"))
    seen.append(client.post("/api/auth/login", json={"email": "scan@example.com", "password": PASSWORD}))
    seen.append(client.post("/api/auth/login", json={"email": "scan@example.com", "password": "wrong-pass-123"}))
    seen.append(client.post("/api/auth/forgot", json={"email": "scan@example.com"}))
    seen.append(client.post("/api/auth/refresh"))
    seen.append(client.post("/api/games/mystery/games", json={}))
    seen.append(client.get("/api/leaderboard/mystery"))
    seen.append(client.get("/api/nothing-here"))
    seen.append(client.post("/api/auth/register", content=b"{bad json", headers={"content-type": "application/json"}))
    for response in seen:
        body = response.text
        for secret in SECRETS:
            assert secret not in body, (response.request.url, secret)
        assert response.headers["cache-control"] == "no-store"
        assert response.headers["x-content-type-options"] == "nosniff"
        assert "strict-transport-security" in response.headers
    token = re.search(r"#token=([\w-]+)", mailer.OUTBOX[-1]["body"]).group(1)
    assert all(token not in response.text for response in seen)
