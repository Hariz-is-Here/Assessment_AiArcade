import argparse
import csv
import json
import math
import os
import secrets
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))

RUNS_PER_GAME = 20
WARMUP_RUNS = 1
THINK_SECONDS = 3
SPENDING_LIMIT_USD = 5.0
PRICE_INPUT_PER_M = 0.0
PRICE_OUTPUT_PER_M = 0.0
GAMES = ["mystery", "kitchen", "quiz"]
SCENARIOS = {
    "mystery": [("ask", "s1", "Where were you between eleven and midnight?"),
                ("ask", "s4", "Who asked for tea for the Tan Sri tonight?"),
                ("ask", "s5", "What did you notice in the conservatory?"),
                ("search", "r1"), ("files", "Who ordered the chamomile tea?"), ("accuse", "s2", "w2")],
    "kitchen": [["rice", "chicken", "spinach", "garlic", "carrot"]],
    "quiz": [("topic", "Malaysia")] + [("round", 0)] * 5,
}
EXPECTED_CALLS = {"mystery": (5, 5), "kitchen": (4, 10), "quiz": (30, 30)}
COLUMNS = ["game", "run", "step", "started_at", "ended_at", "latency_s", "input_tokens", "output_tokens", "cost_usd",
           "outcome", "retries", "model"]
REPORT_PORTS = {"mystery": 28301, "kitchen": 28302, "quiz": 28303}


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
    values.update({k: v for k, v in os.environ.items() if k.startswith(("LLM_", "PRICE_"))})
    return values


def percentile(values, share):
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = max(1, math.ceil(share * len(ordered)))
    return ordered[rank - 1]


def cost(call, price_in=None, price_out=None):
    price_in = PRICE_INPUT_PER_M if price_in is None else price_in
    price_out = PRICE_OUTPUT_PER_M if price_out is None else price_out
    return (int(call["input_tokens"]) * price_in + int(call["output_tokens"]) * price_out) / 1_000_000


class Player:
    def __init__(self, base, secret, run):
        self.base, self.secret, self.run = base, secret, run
        self.actions = []
        self.answers = []

    def call(self, method, path, body=None, action=True):
        data = json.dumps(body).encode() if body is not None else (b"{}" if method == "POST" else None)
        request = urllib.request.Request(self.base + path, data=data, method=method, headers={
            "content-type": "application/json", "x-internal-secret": self.secret, "x-player-id": "AR-REPORT01",
            "x-report-run": str(self.run), "x-request-id": f"req_report{self.run:02d}{secrets.token_hex(3)}"})
        started = time.perf_counter()
        try:
            with urllib.request.urlopen(request, timeout=600) as response:
                raw, status = response.read().decode(), response.status
        except urllib.error.HTTPError as error:
            raw, status = error.read().decode(), error.code
        if action:
            self.actions.append(time.perf_counter() - started)
        if raw.lstrip().startswith("{") and "\n{" not in raw.strip():
            return status, json.loads(raw)
        lines = [json.loads(line) for line in raw.splitlines() if line.strip()]
        return status, next((line.get("game") for line in lines if line.get("type") == "done"), {})


def play_one(game, scenario, base, secret, run):
    player = Player(base, secret, run)
    started = time.perf_counter()
    if game == "mystery":
        game_id = player.call("POST", "/games", action=False)[1]["id"]
        for step in scenario:
            if step[0] == "ask":
                player.call("POST", f"/games/{game_id}/ask", {"suspect": step[1], "question": step[2]})
            elif step[0] == "search":
                player.call("POST", f"/games/{game_id}/search", {"room": step[1]})
            elif step[0] == "files":
                player.call("POST", f"/games/{game_id}/files", {"question": step[1]})
            else:
                player.call("POST", f"/games/{game_id}/accuse", {"suspect": step[1], "weapon": step[2]}, action=False)
                player.call("POST", f"/games/{game_id}/confirm", {"confirm": True})
    elif game == "kitchen":
        clicked = time.perf_counter()
        job = player.call("POST", "/orders", {"ingredients": scenario[0], "allergies": [], "servings": 2}, action=False)[1]
        while True:
            status, body = player.call("GET", f"/orders/{job['id']}", action=False)
            if body.get("finished"):
                break
            time.sleep(0.25)
        player.actions.append(time.perf_counter() - clicked)
    else:
        game_id = player.call("POST", "/games", {"topic": scenario[0][1]}, action=False)[1]["id"]
        for _ in scenario[1:]:
            status, view = player.call("POST", f"/games/{game_id}/round")
            if status == 200:
                time.sleep(THINK_SECONDS)
                player.call("POST", f"/games/{game_id}/answer", {"choice": 0})
                player.answers.append(player.actions[-1])
    return {"game": game, "run": run, "seconds": time.perf_counter() - started, "actions": player.actions,
            "answers": player.answers}


def read_calls(path, price_in, price_out, games=GAMES):
    rows = []
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
        call = json.loads(line)
        if call["game"] not in games or not str(call.get("run", "")).isdigit() or int(call["run"]) < 1:
            continue
        rows.append({"game": call["game"], "run": int(call["run"]), "step": call["step"],
                     "started_at": call["started_at"], "ended_at": call["ended_at"],
                     "latency_s": round(float(call["seconds"]), 4), "input_tokens": int(call["input_tokens"]),
                     "output_tokens": int(call["output_tokens"]),
                     "cost_usd": round(cost(call, price_in, price_out), 8), "outcome": call["outcome"],
                     "retries": int(call["retries"]), "model": call["model"]})
    return rows


def parse_time(stamp):
    return datetime.fromisoformat(stamp).timestamp()


def summarise(game, calls):
    runs = sorted({c["run"] for c in calls})
    per_run = {run: [c for c in calls if c["run"] == run] for run in runs}
    latencies = [c["latency_s"] for c in calls]
    game_seconds = [max(parse_time(c["ended_at"]) for c in rows) - min(parse_time(c["started_at"]) for c in rows)
                    for rows in per_run.values()]
    costs = [sum(c["cost_usd"] for c in rows) for rows in per_run.values()]
    failed = [c for c in calls if c["outcome"] in ("error", "timeout")]
    retried = [c for c in calls if c["retries"] > 0]
    count = len(runs) or 1
    by_step = {}
    for c in calls:
        step = by_step.setdefault(c["step"], {"calls": 0, "cost": 0.0, "seconds": 0.0, "in": 0, "out": 0})
        step["calls"] += 1
        step["cost"] += c["cost_usd"]
        step["seconds"] += c["latency_s"]
        step["in"] += c["input_tokens"]
        step["out"] += c["output_tokens"]
    return {
        "runs": len(runs),
        "calls_avg": round(len(calls) / count, 4),
        "calls_max": max((len(rows) for rows in per_run.values()), default=0),
        "latency_call_avg": round(sum(latencies) / len(latencies), 4) if latencies else 0.0,
        "latency_call_p50": round(percentile(latencies, 0.5), 4),
        "latency_call_p95": round(percentile(latencies, 0.95), 4),
        "latency_game_avg": round(sum(game_seconds) / count, 4) if game_seconds else 0.0,
        "latency_game_p95": round(percentile(game_seconds, 0.95), 4),
        "tokens_in_avg": round(sum(c["input_tokens"] for c in calls) / count, 2),
        "tokens_out_avg": round(sum(c["output_tokens"] for c in calls) / count, 2),
        "cost_game_avg": round(sum(costs) / count, 8) if costs else 0.0,
        "cost_game_max": round(max(costs), 8) if costs else 0.0,
        "error_rate": round(len(failed) / len(calls), 4) if calls else 0.0,
        "retry_rate": round(len(retried) / len(calls), 4) if calls else 0.0,
        "steps": {name: {"calls": v["calls"], "cost_usd": round(v["cost"], 8), "seconds": round(v["seconds"], 3),
                         "input_tokens_avg": round(v["in"] / v["calls"], 1),
                         "output_tokens_avg": round(v["out"] / v["calls"], 1)}
                  for name, v in sorted(by_step.items(), key=lambda item: -item[1]["cost"])},
    }


def add_actions(summary, plays):
    actions = [a for play in plays for a in play["actions"]]
    summary["latency_action_p50"] = round(percentile(actions, 0.5), 4)
    summary["latency_action_p95"] = round(percentile(actions, 0.95), 4)
    summary["actions_measured"] = len(actions)
    answers = [a for play in plays for a in play.get("answers", [])]
    if answers:
        summary["latency_answer_p50"] = round(percentile(answers, 0.5), 4)
        summary["latency_answer_p95"] = round(percentile(answers, 0.95), 4)


def money(value):
    return f"${value:,.4f}" if value < 1 else f"${value:,.2f}"


def write_report(rows, summary, plays, compare=None, stamp=None, folder=ROOT / "reports"):
    folder.mkdir(exist_ok=True)
    stamp = stamp or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    csv_path, md_path = folder / f"cost_report_{stamp}.csv", folder / f"cost_report_{stamp}.md"
    with open(csv_path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    (folder / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    games = {g: s for g, s in summary["games"].items()}
    arcade = summary["arcade"]
    lines = [f"# AI Arcade cost and latency report ({stamp})", "",
             f"Model: **{summary['model']}**. Prices: ${summary['price_input_per_m']} per million input tokens, "
             f"${summary['price_output_per_m']} per million output tokens (from `.env.model` or `.env`).",
             f"Runs: {summary['runs_per_game']} counted games per game after {WARMUP_RUNS} warm-up game (not counted). "
             f"Every number below is computed from `{csv_path.name}` (one row per model call).", ""]
    if summary.get("stopped_early"):
        lines += [f"**Stopped early: the spending limit of ${summary['spending_limit_usd']} was reached.**", ""]
    think = summary.get("quiz_think_seconds", 0)
    quiz_play = (f"5 rounds on Malaysia, answering {think} seconds after each question appears (reading time)" if think
                 else "5 rounds on Malaysia, answering the moment each question appears")
    lines += ["Scenarios (the same every run): Midnight Mansion = 3 interrogations, 1 room search, 1 file search, "
              f"1 accusation. Fridge Wars = rice, chicken, spinach, garlic, carrot. Quiz Showdown = {quiz_play}.", ""]
    names = {"mystery": "Midnight Mansion", "kitchen": "Fridge Wars", "quiz": "Quiz Showdown"}
    for game, s in games.items():
        lines += [f"## {names[game]}", "", "| Measure | Value |", "|---|---|",
                  f"| Model calls per game | average {s['calls_avg']}, maximum {s['calls_max']} |",
                  f"| Latency per call | average {s['latency_call_avg']} s, p50 {s['latency_call_p50']} s, p95 {s['latency_call_p95']} s |",
                  f"| Latency per player action (what the player feels) | p50 {s.get('latency_action_p50', 0)} s, p95 {s.get('latency_action_p95', 0)} s |",
                  f"| Latency per whole game (first call to last call) | average {s['latency_game_avg']} s, p95 {s['latency_game_p95']} s |",
                  f"| Tokens per game | input {s['tokens_in_avg']}, output {s['tokens_out_avg']} (average) |",
                  f"| Cost per game | average {money(s['cost_game_avg'])}, most expensive run {money(s['cost_game_max'])} |",
                  f"| Error and retry rate | errors {s['error_rate'] * 100:.1f}% of calls, retries {s['retry_rate'] * 100:.1f}% |", ""]
        lines += ["| Step | Calls | Cost | Time in model |", "|---|---|---|---|"]
        lines += [f"| {step} | {v['calls']} | {money(v['cost_usd'])} | {v['seconds']} s |" for step, v in s["steps"].items()]
        lines.append("")
    lines += ["## Whole arcade", "", "| Measure | Value |", "|---|---|",
              f"| Games played | {arcade['games']} |", f"| Model calls | {arcade['calls']} |",
              f"| Average cost per game (all three games equally) | {money(arcade['cost_game_avg'])} |",
              f"| Estimated cost per 100 games | {money(arcade['cost_per_100'])} |",
              f"| Estimated cost per 1,000 games | {money(arcade['cost_per_1000'])} |",
              f"| Error rate | {arcade['error_rate'] * 100:.1f}% |", ""]
    top_game, top_step = arcade["most_expensive_step"]
    steps = [(g, name, v) for g, s in games.items() for name, v in s["steps"].items()]
    top = games[top_game]["steps"][top_step]
    busiest = max(steps, key=lambda item: item[2]["calls"])
    if busiest[2]["calls"] > top["calls"]:
        reason = (f"It is not the most called step ({busiest[1]} in {names[busiest[0]]} runs {busiest[2]['calls']} times), "
                  f"but each call is bigger: about {top.get('input_tokens_avg', 0):.0f} input and "
                  f"{top.get('output_tokens_avg', 0):.0f} output tokens, against "
                  f"{busiest[2].get('input_tokens_avg', 0):.0f} and {busiest[2].get('output_tokens_avg', 0):.0f}.")
    else:
        reason = (f"It is also the most called step, at about {top.get('input_tokens_avg', 0):.0f} input and "
                  f"{top.get('output_tokens_avg', 0):.0f} output tokens per call.")
    lines += ["## What it means", "",
              f"If players play the three games equally often, **100 games cost about {money(arcade['cost_per_100'])} and "
              f"1,000 games cost about {money(arcade['cost_per_1000'])}** at today's prices.",
              f"The step that costs the most in total is **{top_step}** in {names[top_game]}: {top['calls']} calls, "
              f"{money(top['cost_usd'])}. {reason}", ""]
    if compare:
        base, other = compare["with"], compare["without"]
        answer = "latency_answer_p50" in base and "latency_answer_p50" in other
        rows_md = []
        if answer:
            rows_md += [f"| Wait after clicking an answer, p50 | {other['latency_answer_p50']} s | {base['latency_answer_p50']} s |",
                        f"| Wait after clicking an answer, p95 | {other['latency_answer_p95']} s | {base['latency_answer_p95']} s |"]
        rows_md += [f"| Every player action, p50 | {other['latency_action_p50']} s | {base['latency_action_p50']} s |",
                    f"| Every player action, p95 | {other['latency_action_p95']} s | {base['latency_action_p95']} s |",
                    f"| Whole game average | {other['latency_game_avg']} s | {base['latency_game_avg']} s |",
                    f"| Model calls per game | {other['calls_avg']} | {base['calls_avg']} |",
                    f"| Cost per game | {money(other['cost_game_avg'])} | {money(base['cost_game_avg'])} |"]
        key = "latency_answer_p50" if answer else "latency_action_p50"
        what = "the wait after clicking an answer" if answer else "the wait per player action"
        before, after = other[key], base[key]
        if after < before:
            verdict = (f"Result: {what} drops from {before} s to {after} s (p50, {round((1 - after / before) * 100)}% "
                       "shorter) for the same calls and cost, because the panel answers while the player is still "
                       "reading. The change is kept.")
        else:
            verdict = f"Result: no gain in this run, {what} was {before} s before and {after} s after (p50)."
            if not think:
                verdict += (" The scripted player answered the moment each question appeared, so the early panel had "
                            "no reading time to work in. The test has to include reading time to show the effect.")
        lines += ["## One change, tested by re-running", "",
                  "Change: Quiz Showdown starts the five-agent panel **as soon as the question is asked**, in parallel "
                  "with the player thinking, instead of after the player answers (`QUIZ_PANEL_EARLY=true`).", "",
                  "| Quiz Showdown | Panel after the answer (before) | Panel started early (after) |", "|---|---|---|",
                  *rows_md, "", verdict, ""]
    lines += ["## How the numbers are made", "",
              "- One row per model call in the CSV, with tokens read from the model's own reply.",
              "- Cost of a call = input tokens x input price + output tokens x output price, divided by one million.",
              "- p50 and p95 use the nearest-rank method: sort the values and take the one at rank ceil(share x n).",
              "- Latency per whole game is the time from the first model call's start to the last call's end in that run.",
              "- Latency per player action is measured by `report.py` around each request the player would make "
              "(gateway and page time not included).", ""]
    md_path.write_text("\n".join(lines), encoding="utf-8")
    return csv_path, md_path


def build_summary(rows, plays, model, price_in, price_out, runs, stopped, limit, games):
    summary = {"date": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "model": model,
               "price_input_per_m": price_in, "price_output_per_m": price_out, "runs_per_game": runs,
               "spending_limit_usd": limit, "stopped_early": stopped, "quiz_think_seconds": THINK_SECONDS, "games": {}}
    for game in games:
        calls = [r for r in rows if r["game"] == game]
        summary["games"][game] = summarise(game, calls)
        add_actions(summary["games"][game], [p for p in plays if p["game"] == game])
        summary[game] = summary["games"][game]
    played = [s for s in summary["games"].values() if s["runs"]]
    average = sum(s["cost_game_avg"] for s in played) / len(played) if played else 0.0
    steps = [(g, step, v["cost_usd"]) for g, s in summary["games"].items() for step, v in s["steps"].items()]
    top = max(steps, key=lambda item: item[2]) if steps else ("quiz", "n/a", 0)
    summary["arcade"] = {"games": sum(s["runs"] for s in played), "calls": len(rows),
                         "cost_game_avg": round(average, 8), "cost_per_100": round(average * 100, 6),
                         "cost_per_1000": round(average * 1000, 6),
                         "error_rate": round(sum(1 for r in rows if r["outcome"] in ("error", "timeout")) / len(rows), 4) if rows else 0.0,
                         "most_expensive_step": [top[0], top[1]]}
    return summary


def play_games(games, runs, urls, secret, recorder_file, price_in, price_out, limit):
    plays, stopped = [], False
    for game in games:
        for run in range(1 - WARMUP_RUNS, runs + 1):
            label = "warm-up" if run < 1 else f"run {run}/{runs}"
            play = play_one(game, SCENARIOS[game], urls[game], secret, run)
            print(f"  {game:8} {label:12} {play['seconds']:.1f} s", flush=True)
            if run >= 1:
                plays.append(play)
            spent = sum(r["cost_usd"] for r in read_calls(recorder_file, price_in, price_out))
            if spent > limit:
                print(f"Spending limit ${limit} reached (spent ${spent:.4f}). Stopping early.")
                return plays, True
    return plays, stopped


def main():
    global PRICE_INPUT_PER_M, PRICE_OUTPUT_PER_M
    parser = argparse.ArgumentParser(description="AI Arcade cost and latency report")
    parser.add_argument("--runs", type=int, default=RUNS_PER_GAME)
    parser.add_argument("--yes", action="store_true", help="do not ask before starting")
    parser.add_argument("--games", nargs="*", default=GAMES)
    parser.add_argument("--limit", type=float, default=float(os.environ.get("SPENDING_LIMIT_USD", SPENDING_LIMIT_USD)))
    parser.add_argument("--allow-fake", action="store_true", help="let the practice model run (for trying the script)")
    parser.add_argument("--compare", action="store_true", help="re-run the quiz without the tested change")
    parser.add_argument("--out", default="", help="folder for the report (default reports/)")
    args = parser.parse_args()
    settings = env_file()
    fake = settings.get("LLM_PROVIDER", "fake").lower() == "fake"
    if fake and not args.allow_fake:
        sys.exit("LLM_PROVIDER is fake. The real report needs a real model in .env.model (or .env). Use --allow-fake to try the script.")
    PRICE_INPUT_PER_M = float(settings.get("PRICE_INPUT_PER_M") or 0)
    PRICE_OUTPUT_PER_M = float(settings.get("PRICE_OUTPUT_PER_M") or 0)
    if not fake and not (PRICE_INPUT_PER_M or PRICE_OUTPUT_PER_M):
        sys.exit("Set PRICE_INPUT_PER_M and PRICE_OUTPUT_PER_M in .env.model (or .env) first (US dollars per million tokens).")
    model = "fake" if fake else settings.get("LLM_MODEL", "")
    low = sum(EXPECTED_CALLS[g][0] for g in args.games) * (args.runs + WARMUP_RUNS)
    high = sum(EXPECTED_CALLS[g][1] for g in args.games) * (args.runs + WARMUP_RUNS)
    extra = (args.runs + WARMUP_RUNS) * EXPECTED_CALLS["quiz"][0] if args.compare else 0
    print(f"Model: {model}. Games: {', '.join(args.games)}. {args.runs} runs each plus {WARMUP_RUNS} warm-up.")
    print(f"Expected model calls: {low + extra} to {high + extra}. Spending limit: ${args.limit}.")
    if not args.yes and input("Continue? (y/n) ").strip().lower() not in ("y", "yes"):
        print("Cancelled.")
        return 1
    from services import running
    out = Path(args.out) if args.out else ROOT / "reports"
    raw = out / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    recorder_file = raw / f"calls_{datetime.now(timezone.utc):%Y%m%d_%H%M%S}.jsonl"
    secret = secrets.token_urlsafe(40)
    scratch = Path(tempfile.mkdtemp(prefix="arcade-report-"))
    env = {"INTERNAL_SECRET": secret, "RECORDER_FILE": str(recorder_file), "ARCADE_DATA_DIR": str(scratch),
           "MYSTERY_DB_URL": "", "LOG_DIR": str(scratch / "logs"), "QUIZ_PANEL_EARLY": "true"}
    if fake:
        env["LLM_PROVIDER"] = "fake"
    with running(args.games, env=env, ports=REPORT_PORTS) as urls:
        plays, stopped = play_games(args.games, args.runs, urls, secret, recorder_file, PRICE_INPUT_PER_M,
                                    PRICE_OUTPUT_PER_M, args.limit)
    time.sleep(0.5)
    rows = read_calls(recorder_file, PRICE_INPUT_PER_M, PRICE_OUTPUT_PER_M)
    summary = build_summary(rows, plays, model, PRICE_INPUT_PER_M, PRICE_OUTPUT_PER_M, args.runs, stopped, args.limit,
                            args.games)
    compare = None
    if args.compare and "quiz" in args.games and not stopped:
        print("Re-running Quiz Showdown with the panel started after the answer (the 'before' version)...")
        other_file = raw / f"compare_{datetime.now(timezone.utc):%Y%m%d_%H%M%S}.jsonl"
        with running(["quiz"], env={**env, "RECORDER_FILE": str(other_file), "QUIZ_PANEL_EARLY": "false"},
                     ports=REPORT_PORTS) as urls:
            other_plays, _ = play_games(["quiz"], args.runs, urls, secret, other_file, PRICE_INPUT_PER_M,
                                        PRICE_OUTPUT_PER_M, args.limit)
        time.sleep(0.5)
        other_rows = read_calls(other_file, PRICE_INPUT_PER_M, PRICE_OUTPUT_PER_M, ["quiz"])
        without = summarise("quiz", other_rows)
        add_actions(without, other_plays)
        compare = {"with": summary["games"]["quiz"], "without": without}
        summary["compare_quiz_panel_after_answer"] = without
    csv_path, md_path = write_report(rows, summary, plays, compare, stamp, out)
    print(f"\nSaved {csv_path.relative_to(ROOT) if csv_path.is_relative_to(ROOT) else csv_path}, "
          f"{md_path.name} and summary.json")
    arcade = summary["arcade"]
    print(f"Average cost per game: {money(arcade['cost_game_avg'])}. Per 100 games: {money(arcade['cost_per_100'])}. "
          f"Per 1,000 games: {money(arcade['cost_per_1000'])}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
