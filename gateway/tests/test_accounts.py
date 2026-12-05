import re
import time
from datetime import timedelta

import pytest
from sqlalchemy import select, text

import accounts
import db
from conftest import PASSWORD, login, new_client, register


def reset_token_from_mail():
    import mailer
    body = mailer.OUTBOX[-1]["body"]
    return re.search(r"#token=([A-Za-z0-9_\-]+)", body).group(1)


@pytest.mark.parametrize("password, reason", [
    ("short1!", "at least 10"),
    ("x" * 257, "at most 256"),
    ("password123", "common"),
    ("Qwertyuiop", "common"),
    ("aaaaaaaaaaaa", "variety"),
])
def test_weak_password_refused(client, password, reason):
    response = register(client, password=password)
    assert response.status_code == 400
    if reason:
        assert reason in response.json()["error"]["message"]


def test_password_same_as_username_or_email_refused(client):
    assert register(client, username="longusername1", password="longusername1").status_code == 400
    assert register(client, email="someone12@ex.io", password="someone12@ex.io").status_code == 400


def test_passwords_must_match(client):
    response = register(client, again="Correct-Horse-43")
    assert response.status_code == 400
    assert response.json()["error"]["field"] == "password_again"


def test_email_trimmed_lowercased_and_unique_ignoring_case(client):
    assert register(client, email="  Ana@Example.COM ").status_code == 200
    with db.SessionLocal() as session:
        assert session.scalar(select(db.User.email)) == "ana@example.com"
    second = register(new_client(), email="ANA@example.com", username="other_name")
    assert second.status_code == 409


def test_database_refuses_duplicate_email_in_other_case():
    with db.SessionLocal() as session:
        session.add(db.User(email="b@x.io", username="bee", game_id="AR-AAAAAAAA", password_hash="h"))
        session.commit()
        session.add(db.User(email="B@X.IO", username="bee2", game_id="AR-BBBBBBBB", password_hash="h"))
        with pytest.raises(Exception):
            session.commit()


@pytest.mark.parametrize("username", ["ab", "a" * 21, "has space", "dash-name", "Admin", "ROOT", "nazi_fan"])
def test_bad_usernames_refused(client, username):
    assert register(client, username=username).status_code == 400


def test_username_unique_ignoring_case(client):
    assert register(client).status_code == 200
    assert register(new_client(), email="other@example.com", username="ANA_123").status_code == 409


def test_invalid_email_refused(client):
    assert register(client, email="not-an-email").status_code == 400


def test_password_stored_only_as_argon2_hash(client):
    response = register(client)
    assert PASSWORD not in response.text
    with db.SessionLocal() as session:
        stored = session.scalar(select(db.User.password_hash))
        raw_rows = session.execute(text("SELECT * FROM users")).fetchall()
    assert stored.startswith("$argon2")
    assert PASSWORD not in stored
    assert all(PASSWORD not in str(row) for row in raw_rows)
    salt_a = stored.split("$")[4]
    register(new_client(), email="b@example.com", username="bee_bee")
    with db.SessionLocal() as session:
        other = session.scalars(select(db.User.password_hash)).all()[1]
    assert other.split("$")[4] != salt_a


def test_password_and_hash_never_returned_or_logged(client, capsys):
    register(client)
    me = client.get("/api/me")
    login(new_client())
    for response in (me,):
        assert "argon2" not in response.text and PASSWORD not in response.text
    captured = capsys.readouterr().out
    assert PASSWORD not in captured and "argon2" not in captured


def test_wrong_password_and_unknown_email_look_the_same(client):
    register(client)
    wrong = login(new_client(), password="Not-The-Password-1")
    unknown = login(new_client(), email="ghost@example.com")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json() == {"error": {"code": "signed_out", "message": "Email or password is wrong."}}


def test_sign_in_takes_the_same_time_for_unknown_email(client):
    register(client)
    def timed(email):
        started = time.perf_counter()
        login(new_client(), email=email, password="Not-The-Password-1")
        return time.perf_counter() - started
    known = sum(timed("ana@example.com") for _ in range(3)) / 3
    unknown = sum(timed(f"ghost{i}@example.com") for i in range(3)) / 3
    assert 0.5 < known / unknown < 2.0


def test_forgot_password_reply_is_the_same_for_known_and_unknown(client):
    register(client)
    known = client.post("/api/auth/forgot", json={"email": "ana@example.com"})
    unknown = client.post("/api/auth/forgot", json={"email": "ghost@example.com"})
    assert known.json() == unknown.json() == {"message": "If that email has an account, a link is on its way."}
    assert len(__import__("mailer").OUTBOX) == 1


def test_reset_token_is_stored_as_hash_and_works_once(client):
    register(client)
    client.post("/api/auth/forgot", json={"email": "ana@example.com"})
    token = reset_token_from_mail()
    with db.SessionLocal() as session:
        stored = session.scalar(select(db.ResetToken.token_hash))
    assert stored != token and len(stored) == 64
    body = {"token": token, "password": "Brand-New-Pass-77", "password_again": "Brand-New-Pass-77"}
    assert client.post("/api/auth/reset", json=body).status_code == 200
    assert client.post("/api/auth/reset", json=body).status_code == 400
    assert login(new_client(), password="Brand-New-Pass-77").status_code == 200
    assert login(new_client()).status_code == 401


def test_expired_reset_token_fails(client):
    register(client)
    client.post("/api/auth/forgot", json={"email": "ana@example.com"})
    token = reset_token_from_mail()
    with db.SessionLocal() as session:
        row = session.scalars(select(db.ResetToken)).one()
        row.expires_at = db.now() - timedelta(minutes=1)
        session.commit()
    body = {"token": token, "password": "Brand-New-Pass-77", "password_again": "Brand-New-Pass-77"}
    assert client.post("/api/auth/reset", json=body).status_code == 400


def test_reset_link_lasts_30_minutes_and_keeps_token_out_of_query(client):
    register(client)
    client.post("/api/auth/forgot", json={"email": "ana@example.com"})
    body = __import__("mailer").OUTBOX[-1]["body"]
    assert "/reset-password#token=" in body and "?token" not in body
    with db.SessionLocal() as session:
        row = session.scalars(select(db.ResetToken)).one()
    minutes = (db.aware(row.expires_at) - db.now()).total_seconds() / 60
    assert 29 < minutes <= 30


def test_reset_signs_out_every_old_session(client):
    register(client)
    other_device = new_client()
    login(other_device)
    assert other_device.get("/api/me").status_code == 200
    client.post("/api/auth/forgot", json={"email": "ana@example.com"})
    body = {"token": reset_token_from_mail(), "password": "Brand-New-Pass-77", "password_again": "Brand-New-Pass-77"}
    client.post("/api/auth/reset", json=body)
    assert other_device.get("/api/me").status_code == 401
    assert client.get("/api/me").status_code == 401
    assert other_device.post("/api/auth/refresh").status_code == 401


def test_reset_new_password_follows_rules(client):
    register(client)
    client.post("/api/auth/forgot", json={"email": "ana@example.com"})
    body = {"token": reset_token_from_mail(), "password": "password123", "password_again": "password123"}
    assert client.post("/api/auth/reset", json=body).status_code == 400


def test_change_password_needs_current_password(client):
    register(client)
    bad = client.post("/api/account/password", json={"current_password": "wrong-one-123", "new_password": "Another-Pass-88",
                                                     "password_again": "Another-Pass-88"})
    assert bad.status_code == 403
    good = client.post("/api/account/password", json={"current_password": PASSWORD, "new_password": "Another-Pass-88",
                                                      "password_again": "Another-Pass-88"})
    assert good.status_code == 200
    assert client.get("/api/me").status_code == 200
    assert login(new_client(), password="Another-Pass-88").status_code == 200


def test_change_username_needs_current_password(client):
    register(client)
    assert client.post("/api/account/username", json={"current_password": "nope-nope-1", "username": "new_name"}).status_code == 403
    response = client.post("/api/account/username", json={"current_password": PASSWORD, "username": "new_name"})
    assert response.json()["user"]["username"] == "new_name"


def test_delete_account_needs_password_and_removes_data(client):
    register(client)
    assert client.post("/api/account/delete", json={"password": "wrong-pass-12"}).status_code == 403
    assert client.post("/api/account/delete", json={"password": PASSWORD}).status_code == 200
    with db.SessionLocal() as session:
        assert session.scalar(select(db.User.id)) is None
    assert login(new_client()).status_code == 401


def test_game_id_is_public_and_stable(client):
    user = register(client).json()["user"]
    assert re.fullmatch(r"AR-[A-Z2-9]{8}", user["game_id"])
    client.post("/api/account/username", json={"current_password": PASSWORD, "username": "renamed_1"})
    assert client.get("/api/me").json()["user"]["game_id"] == user["game_id"]


def test_rules_are_published_for_the_page(client):
    rules = client.get("/api/config").json()["rules"]
    assert rules["min_password"] == 10 and rules["max_password"] == 256


def test_common_password_list_is_loaded():
    with pytest.raises(accounts.AccountError):
        accounts.check_password("1234567890", "a@b.io", "abc")
