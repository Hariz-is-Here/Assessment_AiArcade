# AI Arcade cost and latency report (2026-12-05)

Model: **gpt-6-luna**. Prices: $0.15 per million input tokens, $0.15 per million output tokens (from `.env.model` or `.env`).
Runs: 20 counted games per game after 1 warm-up game (not counted). Every number below is computed from `cost_report_2026-12-05.csv` (one row per model call).

Scenarios (the same every run): Midnight Mansion = 3 interrogations, 1 room search, 1 file search, 1 accusation. Fridge Wars = rice, chicken, spinach, garlic, carrot. Quiz Showdown = 5 rounds on Malaysia, answering 3 seconds after each question appears (reading time).

## Midnight Mansion

| Measure | Value |
|---|---|
| Model calls per game | average 5.0, maximum 5 |
| Latency per call | average 1.0643 s, p50 1.0047 s, p95 1.4309 s |
| Latency per player action (what the player feels) | p50 0.9998 s, p95 1.4432 s |
| Latency per whole game (first call to last call) | average 5.4169 s, p95 6.606 s |
| Tokens per game | input 1579.0, output 178.05 (average) |
| Cost per game | average $0.0003, most expensive run $0.0003 |
| Error and retry rate | errors 0.0% of calls, retries 0.0% |

| Step | Calls | Cost | Time in model |
|---|---|---|---|
| interrogate | 60 | $0.0041 | 63.082 s |
| consult_files | 20 | $0.0008 | 19.125 s |
| search_room | 20 | $0.0004 | 24.226 s |

## Fridge Wars

| Measure | Value |
|---|---|
| Model calls per game | average 9.7, maximum 10 |
| Latency per call | average 1.7358 s, p50 1.2675 s, p95 2.1851 s |
| Latency per player action (what the player feels) | p50 15.1851 s, p95 45.524 s |
| Latency per whole game (first call to last call) | average 17.6417 s, p95 45.178 s |
| Tokens per game | input 5417.3, output 883.1 (average) |
| Cost per game | average $0.0009, most expensive run $0.0010 |
| Error and retry rate | errors 0.0% of calls, retries 0.0% |

| Step | Calls | Cost | Time in model |
|---|---|---|---|
| critic | 58 | $0.0060 | 133.231 s |
| nutritionist | 58 | $0.0059 | 67.985 s |
| chef | 58 | $0.0059 | 116.044 s |
| inspector | 20 | $0.0012 | 19.491 s |

## Quiz Showdown

| Measure | Value |
|---|---|
| Model calls per game | average 30.0, maximum 30 |
| Latency per call | average 1.2055 s, p50 1.1507 s, p95 1.6215 s |
| Latency per player action (what the player feels) | p50 1.138 s, p95 1.7862 s |
| Latency per whole game (first call to last call) | average 21.2147 s, p95 21.763 s |
| Tokens per game | input 5474.35, output 1069.9 (average) |
| Cost per game | average $0.0010, most expensive run $0.0010 |
| Error and retry rate | errors 0.0% of calls, retries 0.0% |

| Step | Calls | Cost | Time in model |
|---|---|---|---|
| question_writer | 100 | $0.0047 | 148.138 s |
| joker | 100 | $0.0032 | 120.88 s |
| professor | 100 | $0.0032 | 119.511 s |
| rookie | 100 | $0.0032 | 118.683 s |
| fact_checker | 100 | $0.0027 | 105.071 s |
| host | 100 | $0.0026 | 111.046 s |

## Whole arcade

| Measure | Value |
|---|---|
| Games played | 60 |
| Model calls | 894 |
| Average cost per game (all three games equally) | $0.0007 |
| Estimated cost per 100 games | $0.0730 |
| Estimated cost per 1,000 games | $0.7301 |
| Error rate | 0.0% |

## What it means

If players play the three games equally often, **100 games cost about $0.0730 and 1,000 games cost about $0.7301** at today's prices.
The step that costs the most in total is **critic** in Fridge Wars: 58 calls, $0.0060. It is not the most called step (question_writer in Quiz Showdown runs 100 times), but each call is bigger: about 631 input and 55 output tokens, against 253 and 62.

## One change, tested by re-running

Change: Quiz Showdown starts the five-agent panel **as soon as the question is asked**, in parallel with the player thinking, instead of after the player answers (`QUIZ_PANEL_EARLY=true`).

| Quiz Showdown | Panel after the answer (before) | Panel started early (after) |
|---|---|---|
| Wait after clicking an answer, p50 | 1.3674 s | 0.0155 s |
| Wait after clicking an answer, p95 | 1.6391 s | 0.0283 s |
| Every player action, p50 | 1.4075 s | 1.138 s |
| Every player action, p95 | 1.7967 s | 1.7862 s |
| Whole game average | 29.5887 s | 21.2147 s |
| Model calls per game | 30.0 | 30.0 |
| Cost per game | $0.0010 | $0.0010 |

Result: the wait after clicking an answer drops from 1.3674 s to 0.0155 s (p50, 99% shorter) for the same calls and cost, because the panel answers while the player is still reading. The change is kept.

## How the numbers are made

- One row per model call in the CSV, with tokens read from the model's own reply.
- Cost of a call = input tokens x input price + output tokens x output price, divided by one million.
- p50 and p95 use the nearest-rank method: sort the values and take the one at rank ceil(share x n).
- Latency per whole game is the time from the first model call's start to the last call's end in that run.
- Latency per player action is measured by `report.py` around each request the player would make (gateway and page time not included).
