import asyncio
import json
import re

import httpx
from fastapi import HTTPException

import logs
from arcade import REQUEST_ID, float_setting, internal_secret, setting

SERVICES = {
    "mystery": setting("MYSTERY_URL", "http://127.0.0.1:8301"),
    "kitchen": setting("KITCHEN_URL", "http://127.0.0.1:8302"),
    "quiz": setting("QUIZ_URL", "http://127.0.0.1:8303"),
}
TIMEOUT_SECONDS = float_setting("GATEWAY_TIMEOUT_SECONDS", 60)
ID = "[A-Za-z0-9_-]{8,64}"
ALLOWED_PATHS = {
    "mystery": [("GET", "case", {"read"}), ("POST", "games", {"new_game"}), ("GET", "games/latest", {"read"}),
                ("GET", "games/{id}", {"read"}),
                ("POST", "games/{id}/ask", {"action", "model"}), ("POST", "games/{id}/search", {"action", "model"}),
                ("POST", "games/{id}/files", {"action", "model"}), ("POST", "games/{id}/accuse", {"action"}),
                ("POST", "games/{id}/confirm", {"action"})],
    "kitchen": [("GET", "options", {"read"}), ("POST", "orders", {"new_game", "model"}),
                ("GET", "orders/current", {"read"}), ("GET", "orders/{id}", {"read"})],
    "quiz": [("GET", "topics", {"read"}), ("POST", "games", {"new_game"}), ("GET", "games/latest", {"read"}),
             ("GET", "games/{id}", {"read"}),
             ("POST", "games/{id}/round", {"action", "model"}), ("POST", "games/{id}/answer", {"action", "model"})],
}
PATTERNS = {game: [(method, re.compile("^" + path.replace("{id}", ID) + "$"), tags) for method, path, tags in rules]
            for game, rules in ALLOWED_PATHS.items()}

_client = None
_loop = None
TRANSPORT = None


def client():
    global _client, _loop
    loop = asyncio.get_running_loop()
    if _client is None or _client.is_closed or _loop is not loop:
        _client = httpx.AsyncClient(timeout=httpx.Timeout(TIMEOUT_SECONDS, connect=3),
                                    limits=httpx.Limits(keepalive_expiry=2),
                                    transport=TRANSPORT or httpx.AsyncHTTPTransport(retries=1))
        _loop = loop
    return _client


async def close():
    global _client
    if _client is not None and not _client.is_closed:
        await _client.aclose()
    _client = None


def allowed(game, path, method="GET"):
    for rule_method, pattern, tags in PATTERNS.get(game, []):
        if rule_method == method and pattern.match(path):
            return tags
    return None


def headers_for(player_id):
    return {"x-internal-secret": internal_secret(), "x-player-id": player_id, "x-request-id": REQUEST_ID.get(),
            "content-type": "application/json", "accept": "application/json, application/x-ndjson"}


async def forward(game, path, method, player, body):
    if game not in SERVICES or allowed(game, path, method) is None:
        raise HTTPException(404, "There is nothing here.")
    url = f"{SERVICES[game]}/{path}"
    request = client().build_request(method, url, headers=headers_for(player),
                                     content=json.dumps(body) if method == "POST" else None)
    try:
        return await client().send(request, stream=True)
    except httpx.ConnectError:
        logs.log_event("ERROR", "game_offline", game=game)
        raise HTTPException(503, "This game is not running right now. Try another game.")
    except httpx.TimeoutException:
        logs.log_event("ERROR", "game_timeout", game=game)
        raise HTTPException(504, "The game took too long to answer. Try again.")
    except httpx.TransportError as error:
        logs.log_event("ERROR", "game_unreachable", game=game, error=type(error).__name__)
        raise HTTPException(503, "This game is not running right now. Try another game.")


async def forget_player(player_id):
    for game, base in SERVICES.items():
        try:
            await client().post(f"{base}/internal/forget", headers=headers_for(player_id), content="{}", timeout=5)
        except httpx.HTTPError:
            logs.log_event("WARNING", "forget_failed", game=game)


async def health():
    status = {}
    for game, base in SERVICES.items():
        try:
            response = await client().get(f"{base}/health", timeout=4)
            status[game] = response.status_code == 200
        except httpx.HTTPError:
            status[game] = False
    return status
