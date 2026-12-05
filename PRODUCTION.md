# Before real players: production plan

What is already built is marked **built**; the rest is what I would add before opening the arcade to the public.

## 1. Evaluation in production

| Item | Why | How |
|---|---|---|
| Run the eval harness in CI on every change (**built**) | Stops a prompt or model change from silently breaking a rule | `.github/workflows/ci.yml` runs `python evals/run.py --model fake` on every push and pull request |
| Safety cases are release blockers (**built**) | A leaked secret or a bypassed allergy check must fail the build | Attack threshold is 100%; `evals/run.py` exits non-zero, CI fails, the PR cannot merge |
| Re-run evals when the model version changes | Providers update models; behaviour shifts | Pin the dated model name in `.env`; on any change run `python evals/run.py --model real` (3 repeats) before switching |
| Sample live games for review | Real players find cases nobody wrote | Each week review 20 random game traces per game; every bad one becomes a new case in `evals/cases/` |
| Player feedback (optional) | Cheap signal on quality | A thumbs up/down after each game, saved with the trace ID |

## 2. Latency and cost

| Item | Why | How |
|---|---|---|
| Record latency, tokens and cost for every model call (**built**) | Same fields as the report, now for real traffic | `shared/logs.py` writes one `model_call` line per call: game, step, model, input/output tokens from the provider's reply, latency, cost, outcome, request ID |
| Dashboard | Shows trends, not one average | From the logs: p50 and p95 latency per game and per model, cost per game, calls per game, error rate, per hour |
| Budgets (**per player per day built**) | A stuck loop or an attacker cannot run up the bill | Daily model actions and tokens per player in the gateway; add a per-game and per-month cap with the provider's own spending limit as the last fence |
| Alerts | Hear about it before the invoice | See section 4 |
| Timeouts and capped retries (**built**) | A slow model must not hang the page | 30 s per model call, at most one retry, 60 s gateway timeout, 240 s cooking job timeout, 45 s quiz panel timeout |
| Re-run the 20-game report after every model or prompt change | Keeps the estimate honest | `python report.py --runs 20 --yes` and compare with the last `reports/summary.json` |

## 3. Logs

Every service (gateway, mystery, kitchen, quiz) writes **one JSON object per line** to stdout and to
`logs/<service>.log` (**built**, `shared/logs.py`). Example:

```json
{"time": "2026-12-04T03:01:22.578Z", "service": "kitchen", "level": "INFO", "event": "model_call",
 "request_id": "req_8f2a91c4d0e7", "player_id": "AR-7K2M9QXD", "game": "kitchen", "step": "critic",
 "model": "gpt-6-luna", "input_tokens": 412, "output_tokens": 96, "latency_ms": 1830, "cost": 0.0004, "outcome": "ok"}
```

| Field | Example |
|---|---|
| Time, service, level | `2026-12-04T03:01:22Z`, `kitchen`, `INFO` |
| Request ID, the same in every service for one click | `req_8f2a91c4d0e7` (made by the gateway, sent as `x-request-id`) |
| Player ID: the public Game ID, never the email | `AR-7K2M9QXD` |
| Game and game ID | `quiz`, `3f9c...` |
| Step and event | `contestant_answer`, `allergy_check_failed`, `rate_limited`, `input_rejected` |
| Model, tokens, latency, cost | `gpt-6-luna`, `412`, `96`, `1830`, `0.0004` |
| Outcome | `ok`, `timeout`, `retry`, `rejected`, `limited` |

### Never log

Passwords, session or refresh tokens, reset tokens, API keys, the internal or proxy secret, cookies, the
`Authorization` header, emails, the killer, the quiz key, or full prompts for ordinary traffic. `shared/logs.py`
drops any field whose name contains `password`, `token`, `secret`, `api_key` or `cookie` and cuts long values to
300 characters; a test logs a field called `password` and proves it is removed. CI greps the compose logs for the
test password and Argon2 hashes.

### Always log

Every rejected input, failed safety check, rate-limit hit, refused token, refresh-token reuse, origin rejection and
query-string rejection: they are what an attack looks like.

### Traces

Full prompts and replies go to the trace store, not the logs: `shared/trace.py` writes them only when
`TRACE_ENABLED=true`, to `traces/<service>/<date>.jsonl` with owner-only permissions, deleted after
`TRACE_KEEP_DAYS` (3 by default). In production I would send them to a self-hosted Langfuse or Arize Phoenix with
the same short retention and developer-only access.

### Housekeeping

Log files rotate at midnight and the last 7 days are kept (`LOG_KEEP_DAYS`). The dashboard counts lines per level;
a jump in `ERROR` or `WARNING` lines is an alert.

## 4. Alerts

| Alert | Condition | Why |
|---|---|---|
| Slow answers | p95 latency per player action above 8 s for 10 minutes | Players feel it before anything breaks |
| Model errors | `model_call` outcome `error`/`timeout` above 5% for 5 minutes | Provider outage or a bad key |
| Daily cost | Model spend today above the daily limit, or 2x yesterday by noon | A loop or an attacker |
| Attacks | More than 50 `rate_limited`, `token_rejected` or `input_rejected` lines from one IP in 10 minutes | Credential stuffing or prompt-injection probing |
| Refresh-token reuse | Any `refresh_reuse_detected` | A stolen session |
| Safety | Any `allergy_check_failed` rate change of more than 3x, or any eval safety failure in CI | The guard is being tested, or broken |
| Service down | `/api/health` shows a game `false` for 2 minutes | The page already says "not running"; someone should fix it |
| Error log lines | `ERROR` lines per minute 3x above the weekly average | Something new broke |
