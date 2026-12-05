import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
TMP = Path(tempfile.mkdtemp(prefix="arcade-mystery-"))
os.environ.update({"ARCADE_ENV_FILE": str(TMP / "none.env"), "LLM_PROVIDER": "fake", "MYSTERY_DB_URL": "",
                   "ARCADE_DATA_DIR": str(TMP), "LOG_DIR": str(TMP / "logs"), "SERVICE_NAME": "mystery",
                   "INTERNAL_SECRET": "internal-secret-for-tests-0123456789-abcdefghijkl"})
sys.path.insert(0, str(HERE))
import paths  # noqa: E402,F401

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import fake_model  # noqa: E402
import main  # noqa: E402
from games import Games  # noqa: E402

SECRET = os.environ["INTERNAL_SECRET"]
PROMPTS = []


def headers(player="AR-PLAYER01"):
    return {"x-internal-secret": SECRET, "x-player-id": player}


@pytest.fixture(autouse=True)
def capture_prompts(monkeypatch):
    PROMPTS.clear()
    real = fake_model.complete

    def spy(game, step, system, user):
        PROMPTS.append({"step": step, "system": system, "user": user})
        return real(game, step, system, user)
    monkeypatch.setattr(fake_model, "complete", spy)
    yield


@pytest.fixture
def client(tmp_path):
    import sqlite3
    from langgraph.checkpoint.sqlite import SqliteSaver
    main._games.clear()
    main._games.append(Games(SqliteSaver(sqlite3.connect(str(tmp_path / "m.db"), check_same_thread=False))))
    with TestClient(main.app) as test_client:
        yield test_client


def new_game(client, player="AR-PLAYER01"):
    response = client.post("/games", headers=headers(player))
    assert response.status_code == 200, response.text
    return response.json()["id"]


def ask(client, game_id, suspect, question, player="AR-PLAYER01"):
    response = client.post(f"/games/{game_id}/ask", json={"suspect": suspect, "question": question}, headers=headers(player))
    import json
    return response, [json.loads(line) for line in response.text.splitlines() if line.strip()]
