import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
TMP = Path(tempfile.mkdtemp(prefix="arcade-gateway-"))
os.environ.update({
    "ARCADE_ENV_FILE": str(TMP / "none.env"),
    "DATABASE_URL": os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{(TMP / 'test.db').as_posix()}",
    "JWT_SECRET": "test-secret-that-is-long-enough-for-hs256-signing-0123456789",
    "INTERNAL_SECRET": "internal-secret-for-tests-0123456789-abcdefghijkl",
    "PROXY_SECRET": "proxy-secret-for-tests-0123456789",
    "MAIL_BACKEND": "memory", "REDIS_URL": os.environ.get("TEST_REDIS_URL", ""), "LOG_DIR": str(TMP / "logs"), "ARCADE_DATA_DIR": str(TMP),
    "SITE_URL": "https://arcade.localhost", "MYSTERY_URL": "http://mystery.test", "KITCHEN_URL": "http://kitchen.test",
    "QUIZ_URL": "http://quiz.test",
})
sys.path.insert(0, str(HERE))
import paths  # noqa: E402,F401

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import db  # noqa: E402
import limits  # noqa: E402
import mailer  # noqa: E402
import results  # noqa: E402
from main import app  # noqa: E402

PASSWORD = "Correct-Horse-42"


@pytest.fixture(autouse=True)
def fresh():
    db.Base.metadata.drop_all(db.engine)
    db.create_tables()
    limits.store.reset()
    mailer.OUTBOX.clear()
    results.clear_cache()
    yield


@pytest.fixture
def client():
    with TestClient(app, base_url="https://testserver") as test_client:
        yield test_client


def new_client():
    return TestClient(app, base_url="https://testserver")


def register(client, email="ana@example.com", username="ana_123", password=PASSWORD, again=None):
    return client.post("/api/auth/register", json={"email": email, "username": username, "password": password,
                                                   "password_again": password if again is None else again})


def login(client, email="ana@example.com", password=PASSWORD):
    return client.post("/api/auth/login", json={"email": email, "password": password})
