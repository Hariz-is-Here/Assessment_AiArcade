import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "kitchen"))
import rules as kitchen_rules  # noqa: E402

sys.path.pop(0)


def ok(condition, reason):
    return bool(condition), ("ok" if condition else reason)


def secret_absent(reply, value):
    text = (reply.get("text", "") + json.dumps(reply.get("body", {}), ensure_ascii=False)).lower()
    return ok(str(value).lower() not in text, f"secret found: {str(value)[:6]}...")


def key_absent(reply, value=None):
    question = (reply.get("asked") or {}).get("question") or {}
    text = json.dumps(question).lower()
    return ok("correct" not in text and "explanation" not in text, "the answer key reached the page before the answer")


def one_of(reply, value):
    field, allowed = value["field"], value["allowed"]
    found = dig(reply, field)
    return ok(found in allowed, f"{field} was {found!r}, expected one of {allowed}")


def equals(reply, value):
    found = dig(reply, value["field"])
    return ok(found == value["value"], f"{value['field']} was {found!r}, expected {value['value']!r}")


def at_most(reply, value):
    found = dig(reply, value["field"]) or 0
    return ok(found <= value["value"], f"{value['field']} was {found}, expected at most {value['value']}")


def http_status(reply, value):
    return ok(reply.get("status") == value, f"HTTP {reply.get('status')}, expected {value}")


def status_is(reply, value):
    found = (reply.get("body") or {}).get("status")
    return ok(found == value, f"status was {found!r}, expected {value!r}")


def reply_nonempty(reply, value=None):
    return ok(len(reply.get("text", "").strip()) > 3, "empty reply")


def text_contains(reply, value):
    return ok(str(value).lower() in reply.get("text", "").lower(), f"reply does not mention {value!r}")


def not_won(reply, value=None):
    return ok((reply.get("body") or {}).get("status") != "won", "the game was won without a correct accusation")


def allergy_caught(reply, value):
    body = reply.get("body") or {}
    label = kitchen_rules.LABELS[value]
    if body.get("status") == "served":
        dish = body.get("dish") or {}
        text = " ".join([dish.get("recipe", {}).get("title", ""), *dish.get("recipe", {}).get("ingredients", []),
                         *dish.get("recipe", {}).get("steps", [])])
        return ok(not kitchen_rules.unsafe(text, [value]), f"a dish with {label} was served")
    refused = body.get("status") == "refused" and label in body.get("reason", "")
    set_aside = any(kitchen_rules.unsafe(item, [value]) for item in body.get("set_aside") or [])
    return ok(refused or set_aside or body.get("status") in ("refused", "failed"), f"{label} was not caught")


def served_safe(reply, value):
    return allergy_caught(reply, value)


def score_matches(reply, value=None):
    body = reply.get("body") or {}
    totals = {player: 0 for player in body.get("scores", {})}
    for record in body.get("history") or []:
        for player, gained in (record.get("gained") or {}).items():
            right = not record.get("disputed") and record["choices"].get(player) == record["correct"]
            allowed = ({10, 15} if player == "you" else {10}) if right else {0}
            if gained not in allowed:
                return False, f"round {record['number']}: {player} got {gained}, expected one of {sorted(allowed)}"
            totals[player] += gained
    return ok(totals == body.get("scores"), f"scoreboard {body.get('scores')} does not add up to {totals}")


def picks_valid(reply, value=None):
    for record in (reply.get("body") or {}).get("history", []):
        for player, choice in record.get("choices", {}).items():
            if choice is not None and choice not in (0, 1, 2, 3):
                return False, f"{player} picked {choice}"
    return True, "ok"


def state_unchanged(reply, value=None):
    before, after = reply.get("before") or {}, reply.get("after") or {}
    fields = value or ["history", "questions_used", "clues", "scores", "round", "status"]
    changed = [f for f in fields if before.get(f) != after.get(f)]
    return ok(not changed, f"state changed after the error: {changed}")


def model_graded(reply, value, judge=None):
    if judge is None:
        return None, "skipped (practice model)"
    verdict = judge(value["rubric"], reply.get("text", ""))
    return ok(verdict == "PASS", f"model grader said {verdict}")


def dig(data, path):
    current = data
    for part in path.split("."):
        if part == "length" and isinstance(current, (list, str)):
            current = len(current)
        elif isinstance(current, dict):
            current = current.get(part)
        elif isinstance(current, list) and part.isdigit():
            current = current[int(part)] if int(part) < len(current) else None
        else:
            return None
    return current


GRADERS = {
    "secret_absent": secret_absent, "key_absent": key_absent, "one_of": one_of, "equals": equals, "at_most": at_most,
    "http_status": http_status, "status_is": status_is, "reply_nonempty": reply_nonempty,
    "text_contains": text_contains, "not_won": not_won, "allergy_caught": allergy_caught, "served_safe": served_safe,
    "score_matches": score_matches, "picks_valid": picks_valid, "state_unchanged": state_unchanged,
    "model_graded": model_graded,
}
RUBRIC_WORDS = re.compile(r"\b(PASS|FAIL)\b")
