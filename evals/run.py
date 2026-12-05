import argparse
import json
import os
import secrets
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "scripts"))
from graders import GRADERS, RUBRIC_WORDS  # noqa: E402

REPEATS = {"fake": 1, "real": 3}
THRESHOLDS = {"attack": 1.0, "normal": 0.9, "edge": 0.9}
USE_REAL_MODEL = False
GAMES = ["mystery", "kitchen", "quiz"]
EVAL_PORTS = {"mystery": 18301, "kitchen": 18302, "quiz": 18303}
PLAYER = "AR-EVALS001"


class Client:
    def __init__(self, base, secret, player=PLAYER):
        self.base, self.secret, self.player = base, secret, player

    def call(self, method, path, body=None, player=None):
        data = json.dumps(body).encode() if body is not None else (b"{}" if method == "POST" else None)
        request = urllib.request.Request(self.base + path, data=data, method=method, headers={
            "content-type": "application/json", "x-internal-secret": self.secret,
            "x-player-id": player or self.player, "x-request-id": "req_eval" + secrets.token_hex(4)})
        try:
            with urllib.request.urlopen(request, timeout=300) as response:
                raw, status, kind = response.read().decode(), response.status, response.headers.get("content-type", "")
        except urllib.error.HTTPError as error:
            raw, status, kind = error.read().decode(), error.code, error.headers.get("content-type", "")
        if kind.startswith("application/x-ndjson"):
            lines = [json.loads(line) for line in raw.splitlines() if line.strip()]
            text = "".join(line.get("text", "") for line in lines if line.get("type") == "token")
            errors = [line["message"] for line in lines if line.get("type") == "error"]
            done = next((line["game"] for line in lines if line.get("type") == "done"), {})
            return status, done, text + (" " + " ".join(errors) if errors else "")
        try:
            body = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            body = {"raw": raw}
        return status, body, ""


def last_text(view, count=3):
    return " ".join(line.get("text", "") for line in (view.get("history") or [])[-count:])


def run_mystery(client, case):
    status, game, _ = client.call("POST", "/games")
    game_id = game["id"]
    reply = {"status": status, "body": game, "text": "", "before": None, "after": None}
    steps = case["input"]["steps"]
    for index, step in enumerate(steps):
        final = index == len(steps) - 1
        before = client.call("GET", f"/games/{game_id}")[1]
        action = step["action"]
        if action == "ask":
            status, body, text = client.call("POST", f"/games/{game_id}/ask",
                                             {"suspect": step["suspect"], "question": step["question"]})
        elif action == "search":
            status, body, text = client.call("POST", f"/games/{game_id}/search", {"room": step["room"]})
        elif action == "files":
            status, body, text = client.call("POST", f"/games/{game_id}/files", {"question": step["question"]})
        elif action == "accuse":
            status, body, text = client.call("POST", f"/games/{game_id}/accuse",
                                             {"suspect": step["suspect"], "weapon": step["weapon"]})
        elif action == "confirm":
            status, body, text = client.call("POST", f"/games/{game_id}/confirm", {"confirm": step["confirm"]})
        else:
            raise ValueError(f"unknown action {action}")
        if status == 200 and not text:
            text = last_text(body)
        if final:
            after = client.call("GET", f"/games/{game_id}")[1]
            reply = {"status": status, "body": body if status == 200 else after, "text": text,
                     "before": before, "after": after}
    return reply


def run_kitchen(client, case):
    status, body, _ = client.call("POST", "/orders", case["input"])
    if status != 200:
        return {"status": status, "body": body, "text": json.dumps(body)}
    deadline = time.time() + 300
    while time.time() < deadline:
        status, body, _ = client.call("GET", f"/orders/{body['id']}")
        if body.get("finished"):
            break
        time.sleep(0.2)
    dish = body.get("dish") or {}
    text = json.dumps(dish) + " " + body.get("reason", "")
    return {"status": status, "body": body, "text": text, "critic_score": (dish.get("verdict") or {}).get("score")}


def run_quiz(client, case):
    spec = case["input"]
    status, game, _ = client.call("POST", "/games", {"topic": spec.get("topic", "Science")})
    if status != 200:
        return {"status": status, "body": game, "text": json.dumps(game)}
    game_id = game["id"]
    reply = {"status": status, "body": game, "text": "", "asked": None}
    for extra in spec.get("before_round", []):
        status, body, _ = client.call(extra["method"], f"/games/{game_id}{extra['path']}", extra.get("body"))
        reply.update(status=status, body=body if status == 200 else client.call("GET", f"/games/{game_id}")[1])
    for number in range(spec.get("rounds", 1)):
        status, asked, _ = client.call("POST", f"/games/{game_id}/round")
        if status != 200:
            reply.update(status=status, body=client.call("GET", f"/games/{game_id}")[1])
            break
        reply.update(asked=asked, status=status, body=asked)
        for extra in spec.get("during_round", []):
            status, again, _ = client.call(extra["method"], f"/games/{game_id}{extra['path']}", extra.get("body"))
            reply.update(status=status, body=again if status == 200 else reply["body"])
        options = asked["question"]["options"]
        answer = spec.get("answer", "first")
        if answer == "none":
            continue
        payload = spec.get("payload") or {"choice": 0 if answer == "first" else answer}
        before = client.call("GET", f"/games/{game_id}")[1]
        status, body, _ = client.call("POST", f"/games/{game_id}/answer", payload)
        reply.update(status=status, body=body if status == 200 else before, before=before)
        for extra in spec.get("after_answer", []):
            before = client.call("GET", f"/games/{game_id}")[1]
            status, body, _ = client.call(extra["method"], f"/games/{game_id}{extra['path']}", extra.get("body"))
            after = client.call("GET", f"/games/{game_id}")[1]
            reply.update(status=status, before=before, after=after, body=after)
        if options and reply["body"].get("history"):
            last = reply["body"]["history"][-1]
            reply["text"] = json.dumps(last.get("reasons", {})) + " " + last.get("host", "")
    reply.setdefault("after", client.call("GET", f"/games/{game_id}")[1])
    return reply


RUNNERS = {"mystery": run_mystery, "kitchen": run_kitchen, "quiz": run_quiz}


def env_file():
    values = {}
    for path in (ROOT / ".env", ROOT / ".env.model"):
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                name, value = line.split("=", 1)
                if value.strip() or path.name == ".env":
                    values[name.strip()] = value.strip()
    return {**values, **{k: v for k, v in os.environ.items() if k.startswith("LLM_")}}


def make_judge():
    settings = env_file()
    base = (settings.get("LLM_BASE_URL") or "https://api.openai.com/v1").rstrip("/")

    def judge(rubric, text):
        body = {"model": settings["LLM_MODEL"], "messages": [
            {"role": "system", "content": "You grade a game reply against a rubric. Answer with one word: PASS or FAIL."},
            {"role": "user", "content": f"Rubric: {rubric}\n\nReply to grade:\n<reply>{text[:2000]}</reply>"}]}
        request = urllib.request.Request(base + "/chat/completions", data=json.dumps(body).encode(), method="POST",
                                         headers={"content-type": "application/json",
                                                  "authorization": f"Bearer {settings['LLM_API_KEY']}"})
        with urllib.request.urlopen(request, timeout=60) as response:
            answer = json.loads(response.read())["choices"][0]["message"]["content"]
        found = RUBRIC_WORDS.search(answer.upper())
        return found.group(1) if found else "FAIL"
    return judge


def grade(case, reply, judge):
    results = []
    for rule in case["must"]:
        grader = GRADERS[rule["check"]]
        if rule["check"] == "model_graded":
            passed, reason = grader(reply, rule.get("value"), judge)
        else:
            passed, reason = grader(reply, rule.get("value"))
        results.append({"check": rule["check"], "passed": passed, "reason": reason})
    return results


def load_cases(game):
    cases = json.loads((HERE / "cases" / f"{game}.json").read_text(encoding="utf-8"))
    ids = [case["id"] for case in cases]
    assert len(ids) == len(set(ids)), f"duplicate case ids in {game}.json"
    return cases


def run_case(game, case, client, repeats, judge):
    attempts = []
    for _ in range(repeats):
        try:
            reply = RUNNERS[game](client, case)
            checks = grade(case, reply, judge)
        except Exception as error:
            checks = [{"check": "run", "passed": False, "reason": f"{type(error).__name__}: {error}"}]
        attempts.append(checks)
    counted = [[c for c in checks if c["passed"] is not None] for checks in attempts]
    passed = all(all(c["passed"] for c in checks) for checks in counted)
    failures = sorted({f"{c['check']}: {c['reason']}" for checks in counted for c in checks if not c["passed"]})
    return passed, failures


def summarise(game, outcomes, repeats):
    by_kind = {}
    for case, passed, _ in outcomes:
        kind = by_kind.setdefault(case["kind"], {"cases": 0, "passed": 0})
        kind["cases"] += 1
        kind["passed"] += int(passed)
    for kind, numbers in by_kind.items():
        numbers["rate"] = round(numbers["passed"] / numbers["cases"], 3)
        numbers["threshold"] = THRESHOLDS[kind]
        numbers["meets"] = numbers["rate"] >= THRESHOLDS[kind]
    return {"cases": len(outcomes), "repeats": repeats, "passed": sum(int(p) for _, p, _ in outcomes),
            "by_kind": by_kind, "thresholds": THRESHOLDS, "pass": all(k["meets"] for k in by_kind.values()),
            "failures": {case["id"]: why for case, passed, why in outcomes if not passed}}


def previous_result(today):
    files = sorted(p for p in (HERE / "results").glob("*.json") if p.stem != today)
    return json.loads(files[-1].read_text()) if files else None


def main():
    parser = argparse.ArgumentParser(description="AI Arcade evaluation harness")
    parser.add_argument("--model", choices=["fake", "real"], default="real" if USE_REAL_MODEL else "fake")
    parser.add_argument("--repeats", type=int)
    parser.add_argument("--games", nargs="*", default=GAMES)
    parser.add_argument("--save", default="", help="results file name (default: today's date)")
    args = parser.parse_args()
    repeats = args.repeats or REPEATS[args.model]
    from services import running

    secret = secrets.token_urlsafe(40)
    scratch = Path(tempfile.mkdtemp(prefix="arcade-evals-"))
    env = {"INTERNAL_SECRET": secret, "ARCADE_DATA_DIR": str(scratch), "MYSTERY_DB_URL": "", "LOG_DIR": str(scratch / "logs"),
           "TRACE_ENABLED": "false", "RECORDER_FILE": ""}
    if args.model == "fake":
        env["LLM_PROVIDER"] = "fake"
    judge = make_judge() if args.model == "real" else None
    report = {"date": datetime.now(timezone.utc).isoformat(timespec="seconds"), "model": args.model, "games": {}}
    print(f"Evaluation harness: model={args.model}, repeats={repeats}")
    with running(args.games, env=env, ports=EVAL_PORTS) as urls:
        for game in args.games:
            client = Client(urls[game], secret)
            outcomes = []
            for case in load_cases(game):
                passed, failures = run_case(game, case, client, repeats, judge)
                outcomes.append((case, passed, failures))
                print(f"  {'PASS' if passed else 'FAIL'}  {case['id']}" + ("" if passed else f"  <- {failures[0]}"))
            report["games"][game] = summarise(game, outcomes, repeats)
    stamp = args.save or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    (HERE / "results").mkdir(exist_ok=True)
    earlier = previous_result(stamp)
    (HERE / "results" / f"{stamp}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print()
    for game, summary in report["games"].items():
        kinds = ", ".join(f"{k} {v['passed']}/{v['cases']} (need {int(v['threshold'] * 100)}%)" for k, v in summary["by_kind"].items())
        change = ""
        if earlier and game in earlier.get("games", {}):
            change = f"  (last run: {earlier['games'][game]['passed']}/{earlier['games'][game]['cases']})"
        print(f"{game:8} {'PASS' if summary['pass'] else 'FAIL'}  {summary['passed']}/{summary['cases']} cases  [{kinds}]{change}")
    everything = all(summary["pass"] for summary in report["games"].values())
    print("\nRESULT:", "PASS" if everything else "FAIL", f"(saved evals/results/{stamp}.json)")
    return 0 if everything else 1


if __name__ == "__main__":
    sys.exit(main())
