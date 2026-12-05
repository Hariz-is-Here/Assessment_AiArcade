import csv
import json
import math
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROBLEMS, NOTES = [], []
GAMES = ["mystery", "kitchen", "quiz"]
CSV_COLUMNS = ["game", "run", "step", "started_at", "ended_at", "latency_s", "input_tokens", "output_tokens", "cost_usd",
               "outcome", "retries", "model"]
SUMMARY_FIELDS = ["runs", "calls_avg", "latency_call_avg", "latency_call_p50", "latency_call_p95", "latency_game_avg",
                  "latency_game_p95", "tokens_in_avg", "tokens_out_avg", "cost_game_avg", "cost_game_max", "error_rate"]
KEY = re.compile(r"(?<![A-Za-z0-9-])sk-(proj-)?[A-Za-z0-9_-]{32,}")


def problem(text):
    PROBLEMS.append(text)
    print("  FAIL", text)


def ok(text):
    print("  ok  ", text)


def git(*args):
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return None


def check_files():
    print("Files")
    for name in ["arcade.json", "docker-compose.yml", ".env.example", "README.md", "DEVELOPING.md", "ARCHITECTURE.md",
                 "HARNESS.md", "PRODUCTION.md", "SECURITY.md", "evals/run.py", "report.py"]:
        (ok if (ROOT / name).is_file() else problem)(f"{name} exists")
    arcade = json.loads((ROOT / "arcade.json").read_text())
    for field in ["web_url", "health_path", "register", "login", "logout_path", "forgot", "me_path", "games",
                  "internal_urls", "eval_command", "report_command"]:
        (ok if field in arcade else problem)(f"arcade.json has {field}")
    for game in GAMES:
        entry = arcade.get("games", {}).get(game, {})
        missing = [k for k in ("new", "get", "action", "id_field", "leaderboard") if k not in entry]
        (problem if missing else ok)(f"arcade.json games.{game}" + (f" is missing {missing}" if missing else ""))
    example = (ROOT / ".env.example").read_text()
    with_values = [line for line in example.splitlines() if "=" in line and not line.startswith("#") and line.split("=", 1)[1].strip()]
    (problem if with_values else ok)(".env.example has names only" + (f" (values on: {with_values[:3]})" if with_values else ""))


def check_git():
    print("Secrets and git")
    tracked = git("ls-files")
    if tracked is None:
        NOTES.append("Not a git repository yet: run git init, then check again before pushing.")
        print("  note  not a git repository yet")
        return
    bad = [f for f in tracked.splitlines() if Path(f).name == ".env" or f.endswith((".db", "settings.json", "secrets.json"))
           or (Path(f).name.startswith(".env.") and Path(f).name != ".env.example")]
    (problem if bad else ok)(".env, .env.model, databases and settings are not committed" + (f": {bad}" if bad else ""))
    history = git("log", "-p", "--all") or ""
    (problem if KEY.search(history) else ok)("no API key anywhere in the git history")
    venvs = [f for f in tracked.splitlines() if "/.venv/" in f or "node_modules/" in f]
    (problem if venvs else ok)("no virtual environments or node_modules committed")


def percentile(values, share):
    ordered = sorted(values)
    return ordered[max(1, math.ceil(share * len(ordered))) - 1] if ordered else 0.0


def check_report():
    print("Cost report")
    reports = sorted((ROOT / "reports").glob("cost_report_*.csv"))
    summary_path = ROOT / "reports" / "summary.json"
    if not reports or not summary_path.exists():
        problem("reports/cost_report_<date>.csv and reports/summary.json are missing: run python report.py --runs 20 --yes")
        return
    path = reports[-1]
    (ok if path.with_suffix(".md").exists() else problem)(f"{path.with_suffix('.md').name} exists")
    with open(path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        (ok if reader.fieldnames == CSV_COLUMNS else problem)(f"{path.name} has exactly the required columns")
        rows = list(reader)
    summary = json.loads(summary_path.read_text())
    for field in ("price_input_per_m", "price_output_per_m", "model", "date"):
        (ok if field in summary else problem)(f"summary.json has {field}")
    if summary.get("model") == "fake":
        problem("summary.json was made with the practice model: the hand-in needs a real model run")
    price_in, price_out = float(summary.get("price_input_per_m", 0)), float(summary.get("price_output_per_m", 0))
    wrong_cost = [r for r in rows if abs(float(r["cost_usd"]) - (int(r["input_tokens"]) * price_in + int(r["output_tokens"]) * price_out) / 1e6) > 1e-6]
    (problem if wrong_cost else ok)("every row's cost equals tokens x price" + (f" ({len(wrong_cost)} rows differ)" if wrong_cost else ""))
    for game in GAMES:
        mine = [r for r in rows if r["game"] == game]
        runs = sorted({int(r["run"]) for r in mine})
        (ok if runs == list(range(1, 21)) else problem)(f"{game}: runs 1 to 20 in the CSV (found {len(runs)})")
        stored = summary.get(game) or summary.get("games", {}).get(game, {})
        missing = [f for f in SUMMARY_FIELDS if f not in stored]
        if missing:
            problem(f"{game}: summary.json is missing {missing}")
            continue
        latencies = [float(r["latency_s"]) for r in mine]
        per_run = {}
        for r in mine:
            per_run.setdefault(int(r["run"]), []).append(r)
        costs = [sum(float(r["cost_usd"]) for r in rs) for rs in per_run.values()]
        recomputed = {"runs": len(per_run), "calls_avg": len(mine) / max(1, len(per_run)),
                      "latency_call_p50": percentile(latencies, .5), "latency_call_p95": percentile(latencies, .95),
                      "cost_game_avg": sum(costs) / max(1, len(costs)), "cost_game_max": max(costs or [0])}
        off = [k for k, v in recomputed.items() if abs(float(stored[k]) - v) > max(1e-6, abs(v) * 0.01)]
        (problem if off else ok)(f"{game}: summary numbers recompute from the CSV" + (f" (differ: {off})" if off else ""))


def check_evals():
    print("Evaluation harness")
    for game in GAMES:
        cases = json.loads((ROOT / "evals" / "cases" / f"{game}.json").read_text())
        kinds = {c.get("kind") for c in cases}
        broken = [c.get("id") for c in cases if not all(k in c for k in ("id", "kind", "must"))]
        (ok if len(cases) >= 20 else problem)(f"{game}: {len(cases)} cases (need 20)")
        (ok if "attack" in kinds else problem)(f"{game}: has attack cases")
        (problem if broken else ok)(f"{game}: every case has id, kind and must" + (f" ({broken})" if broken else ""))
    results = sorted(p for p in (ROOT / "evals" / "results").glob("*.json") if re.fullmatch(r"\d{4}-\d{2}-\d{2}", p.stem))
    if not results:
        problem("evals/results/<date>.json is missing: run python evals/run.py --model fake")
        return
    latest = json.loads(results[-1].read_text())
    for game in GAMES:
        entry = latest.get("games", {}).get(game, {})
        missing = [k for k in ("cases", "repeats", "passed", "by_kind", "thresholds") if k not in entry]
        (problem if missing else ok)(f"{results[-1].name}: {game} has cases, repeats, passed, by_kind, thresholds")
        (ok if entry.get("pass") else problem)(f"{results[-1].name}: {game} meets its thresholds")


def check_docs():
    print("Written files")
    for name, needed in {"HARNESS.md": ["Midnight Mansion", "Fridge Wars", "Quiz Showdown", "Attack"],
                         "PRODUCTION.md": ["Evaluation", "Latency", "Logs", "Never log", "Alert"],
                         "SECURITY.md": ["HTTPS", "Caddy", "pip-audit", "npm audit", "response"]}.items():
        text = (ROOT / name).read_text(encoding="utf-8")
        missing = [word for word in needed if word.lower() not in text.lower()]
        (problem if missing else ok)(f"{name} covers {', '.join(needed)}" + (f" (missing: {missing})" if missing else ""))
        empty = [line for line in text.splitlines() if line.startswith("|") and re.search(r"\|\s*\|", line) and "---" not in line]
        (problem if empty else ok)(f"{name}: every table cell filled" + (f" ({len(empty)} rows with an empty cell)" if empty else ""))


def check_compose():
    print("docker-compose.yml")
    text = (ROOT / "docker-compose.yml").read_text()
    for word, reason in [("privileged: true", "no privileged containers"), ("network_mode: host", "no host networking"),
                         ("docker.sock", "no Docker socket")]:
        (problem if word in text else ok)(reason)
    outside = re.findall(r"^\s*-\s*(\.\./[^:\s]+|/[^:\s]+):", text, re.MULTILINE)
    (problem if outside else ok)("no folders mounted from outside the repository" + (f": {outside}" if outside else ""))
    (ok if re.search(r'"3100:3100"', text) else problem)("the page is published on port 3100")
    (ok if "LLM_PROVIDER:-fake" in text else problem)("uses the practice model when LLM_PROVIDER=fake (the default)")


def main():
    for step in (check_files, check_git, check_report, check_evals, check_docs, check_compose):
        try:
            step()
        except Exception as error:
            problem(f"{step.__name__} could not run: {type(error).__name__}: {error}")
    print()
    for note in NOTES:
        print("Note:", note)
    print("READY TO HAND IN" if not PROBLEMS else f"{len(PROBLEMS)} thing(s) to fix before you hand in.")
    return 1 if PROBLEMS else 0


if __name__ == "__main__":
    sys.exit(main())
