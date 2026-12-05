import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
TMP = Path(tempfile.mkdtemp(prefix="arcade-quiz-"))
os.environ.update({"ARCADE_ENV_FILE": str(TMP / "none.env"), "LLM_PROVIDER": "fake", "ARCADE_DATA_DIR": str(TMP),
                   "LOG_DIR": str(TMP / "logs"), "SERVICE_NAME": "quiz",
                   "INTERNAL_SECRET": "internal-secret-for-tests-0123456789-abcdefghijkl"})
sys.path.insert(0, str(HERE))
import paths  # noqa: E402,F401

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import fake_model  # noqa: E402
import llm  # noqa: E402
import main  # noqa: E402

SECRET = os.environ["INTERNAL_SECRET"]


def headers(player="AR-QUIZ0001"):
    return {"x-internal-secret": SECRET, "x-player-id": player}


@pytest.fixture(autouse=True)
def clean():
    llm.SEEN.clear()
    main.games.games.clear()
    yield


@pytest.fixture
def client():
    with TestClient(main.app) as test_client:
        yield test_client


def right_index(question):
    return question["options"].index(fake_model.right_answer(question["question"]))
