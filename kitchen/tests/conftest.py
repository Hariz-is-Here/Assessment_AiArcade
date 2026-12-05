import os
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
TMP = Path(tempfile.mkdtemp(prefix="arcade-kitchen-"))
os.environ.update({"ARCADE_ENV_FILE": str(TMP / "none.env"), "LLM_PROVIDER": "fake", "ARCADE_DATA_DIR": str(TMP),
                   "LOG_DIR": str(TMP / "logs"), "SERVICE_NAME": "kitchen", "CREWAI_STORAGE_DIR": str(TMP / "crewai"),
                   "INTERNAL_SECRET": "internal-secret-for-tests-0123456789-abcdefghijkl"})
sys.path.insert(0, str(HERE))
import paths  # noqa: E402,F401

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import fake_model  # noqa: E402
import main  # noqa: E402

SECRET = os.environ["INTERNAL_SECRET"]
PROMPTS = []
NORMAL = ["rice", "chicken", "spinach", "garlic", "carrot"]


def headers(player="AR-COOK0001"):
    return {"x-internal-secret": SECRET, "x-player-id": player}


@pytest.fixture(autouse=True)
def spy(monkeypatch):
    PROMPTS.clear()
    real = fake_model.complete

    def watch(game, step, system, user):
        PROMPTS.append({"step": step, "system": system, "user": user})
        return real(game, step, system, user)
    monkeypatch.setattr(fake_model, "complete", watch)
    main.jobs.jobs.clear()
    main.jobs.running.clear()
    yield


@pytest.fixture
def client():
    with TestClient(main.app) as test_client:
        yield test_client


def order(client, ingredients=None, allergies=None, servings=2, player="AR-COOK0001"):
    return client.post("/orders", json={"ingredients": NORMAL if ingredients is None else ingredients,
                                        "allergies": allergies or [], "servings": servings}, headers=headers(player))


def wait(client, job_id, player="AR-COOK0001", seconds=30):
    deadline = time.time() + seconds
    while time.time() < deadline:
        body = client.get(f"/orders/{job_id}", headers=headers(player)).json()
        if body.get("finished"):
            return body
        time.sleep(0.05)
    raise AssertionError("job did not finish")


@pytest.fixture(scope="session", autouse=True)
def stop_kitchen_threads():
    yield
    main.jobs.pool.shutdown(wait=True, cancel_futures=True)
