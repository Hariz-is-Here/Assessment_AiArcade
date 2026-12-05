import json

import logs


def test_secret_fields_never_reach_the_log(capsys):
    logs.setup("gateway")
    logs.log_event("INFO", "test_event", password="Correct-Horse-42", api_key="sk-test-123", session_token="abc",
                   email="ana@example.com", internal_secret="x" * 40, game="quiz", note="y" * 1000)
    line = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    for name in ("password", "api_key", "session_token", "email", "internal_secret"):
        assert name not in line
    assert "Correct-Horse-42" not in json.dumps(line)
    assert line["game"] == "quiz" and len(line["note"]) <= logs.MAX_FIELD_LENGTH + 3


def test_log_lines_are_structured(capsys):
    logs.setup("gateway")
    logs.log_event("WARNING", "rate_limited", request_id="req_123456789abc", player_id="AR-TEST0001", rule="login")
    line = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert {"time", "service", "level", "event", "request_id", "player_id"} <= set(line)
    assert line["level"] == "WARNING" and line["player_id"] == "AR-TEST0001"
