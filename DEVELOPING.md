# Developing AI Arcade

## What you need

- **Python 3.11 or newer** to run the scripts. A conda environment works well:
  ```bash
  conda activate game        # or any Python 3.11+ environment
  python --version           # must say 3.11 or newer
  ```
  You never install CrewAI, Google ADK or LangGraph into that environment yourself. `scripts/setup.py` makes **one
  small virtual environment per service** (`gateway/.venv`, `mystery/.venv`, `kitchen/.venv`, `quiz/.venv`)
  using that Python, because the frameworks pin different versions of the same libraries (for example CrewAI
  needs `httpx==0.28.1`, while the others install `0.29`).
- **Node.js** (current LTS) for the Nuxt 4 app.
- **Docker** for PostgreSQL, Redis and the Mailpit test mailbox (or for running everything with one command).
- Optional: **Caddy 2.11.9 or newer** for HTTPS (`Caddyfile`).

## Set up (once)

```bash
git clone https://github.com/Hariz-is-Here/Assessment_AiArcade.git ai-arcade
cd ai-arcade
conda activate game
python scripts/setup.py
```

`setup.py` creates the four virtual environments, installs each service's `requirements.txt`, runs `npm ci` in
`frontend/`, and creates `.env` from `.env.example` with fresh random secrets (it never overwrites an existing
`.env`). The practice model is on by default (`LLM_PROVIDER=fake`), so everything works with no API key.
If Docker is installed, `.env` points at PostgreSQL and Redis (the Developer build in the brief); without Docker it
falls back to SQLite files and in-memory rate limits so you can still play.

To use the real model, fill in `.env.model` (a separate file just for the model settings, with suggestions on each
line; a filled-in value there wins over `.env`, a blank one is ignored, and git, Docker and the installer build all
skip it). Or edit the same names in `.env`:

```ini
LLM_PROVIDER=openai
LLM_MODEL=gpt-6-luna
LLM_API_KEY=sk-...            # your key, only in .env.model or .env, never committed
LLM_REASONING_EFFORT=none     # reasoning models (gpt-6-luna): no hidden thinking, so the quiz stays fast
PRICE_INPUT_PER_M=...         # your model's prices, for the cost report and logs
PRICE_OUTPUT_PER_M=...
```

Any OpenAI-compatible provider works: set `LLM_BASE_URL` to its address.

## Start

```bash
conda activate game
python scripts/start.py
```

`start.py` first starts PostgreSQL, Redis and Mailpit in Docker (`docker/dev-services.yml`, ports bound to this
computer only), then the gateway, the three games and the Nuxt dev server. Open http://localhost:3100. Reset emails
arrive in Mailpit at http://localhost:8025. `Ctrl+C` stops the arcade; `python scripts/start.py --stop-docker`
stops the containers.

Other ways to run:

| Command | What it does |
|---|---|
| `docker compose up --build` | The whole system in containers (page on port 3100), practice model unless `LLM_PROVIDER` is set |
| `python scripts/services.py` | Only the four Python services (no Nuxt), handy when working on the backend |
| `python scripts/services.py mystery` | Only one service |
| `caddy run --config Caddyfile` | HTTPS at https://arcade.localhost in front of the Nuxt server (run `caddy trust` once) |
| `cd quiz && .venv/bin/adk web .` | Google ADK's developer page, to watch the quiz panel agents work (Windows: `.venv\Scripts\adk web .`) |

## Test

```bash
python scripts/test_all.py                 # every service's tests in its own venv, then the eval harness
python evals/run.py --model fake           # eval harness only: one PASS/FAIL per game (free)
python evals/run.py --model real           # eval harness with the real model, 3 repeats per case
python scripts/e2e_check.py http://localhost:3100   # sign up, sign in, play all three games, attacks
python scripts/check_submission.py         # checks the hand-in the way the instructor's checker does
```

Run one service's tests: `cd kitchen && .venv/bin/python -m pytest -q tests` (Windows: `.venv\Scripts\python`).

The gateway tests use SQLite and in-memory limits unless you give them a real database:
`TEST_DATABASE_URL=postgresql+psycopg://... TEST_REDIS_URL=redis://... REDIS_TEST_URL=redis://...` (CI does this).

## Cost and latency report

```bash
python report.py --runs 20 --yes --compare
```

Plays 1 warm-up plus 20 counted games of each game with a fixed script against the real model, asks
"Continue? (y/n)" first unless `--yes`, stops at the spending limit (`--limit`, default $5), and writes
`reports/cost_report_<date>.md`, `.csv` and `reports/summary.json`. `--compare` re-runs the quiz with the tested
change turned off. Try the script for free with `python report.py --runs 2 --allow-fake --out /tmp/report`.

## Stop

`Ctrl+C` in the terminal running `start.py` or `services.py`. Then `python scripts/start.py --stop-docker` to stop
the developer containers (`docker compose -f docker/dev-services.yml down -v` also deletes their data). For the
all-in-Docker version: `docker compose down` (add `-v` to delete its volumes).

## Build the Player installers

Push a version tag and GitHub Actions builds both installers and attaches them to a Release:

```bash
git tag v1.0.0
git push origin v1.0.0
```

To build on your own machine: `python installer/build.py --version 1.0.0` (Windows needs Inno Setup 6; Linux needs
`dpkg-deb`). Each service is bundled with PyInstaller from its own fresh virtual environment, then the launcher, then
the static Nuxt pages. The build refuses to package any `.env`, settings file, database or anything that looks like
an API key. To try a bundle without a key: set `AIARCADE_PRACTICE_MODEL=1` before starting `dist/AIArcade/AIArcade`.

## Folder map

```
ai-arcade/
├─ shared/            settings (arcade.py), practice model, call recorder, JSON logs, traces, FastAPI helpers
├─ harness/           guard.py (input cleaning, output validation, budgets, never_in) and attack_demo.py
├─ gateway/           FastAPI: accounts, JWT, rate limits, forwarding, leaderboards (+ tests)
├─ mystery/           Midnight Mansion: LangGraph graph, case data, solution file, case search (+ tests)
├─ kitchen/           Fridge Wars: CrewAI crew and flow, allergy rules, background jobs (+ tests)
├─ quiz/              Quiz Showdown: Google ADK agents, engine with timer and scoring (+ tests)
├─ frontend/          Nuxt 4 app: picker, three game screens, leaderboards, server proxy to the gateway
│  └─ app/            composables/ (the only code that calls /api), pages/, components/ (MansionMap, KitchenStage,
│                     QuizStage, ScaledStage, PlayTabs, PixelSprite), utils/ (pixel.ts, sprites.ts, mansion.ts,
│                     stages.ts, sfx.ts, games.ts), assets/css/main.css (the 8-bit theme)
├─ evals/             cases/*.json, graders.py, run.py, results/
├─ report.py          cost and latency report
├─ scripts/           setup, start, services, test_all, e2e_check, check_submission
├─ installer/         launcher, PyInstaller recipes, Inno Setup script, Linux packaging, build.py
├─ docker/            Dockerfiles, entrypoint and the secret generator used by docker-compose.yml
├─ .github/workflows/ ci.yml (tests, evals, compose smoke test), release.yml (installers)
└─ Caddyfile, docker-compose.yml, arcade.json, .env.example
```

## How to add a game

1. Make a folder `newgame/` with `main.py` built on `shared/service.py` (`make_app("newgame")`), every route
   depending on `from_gateway`, a `/health` route (free from `make_app`) and `/internal/forget`.
2. Put the rules in plain Python (`rules.py`) and decide what the model must never see. Use `harness/guard.py`.
3. Give it its own `requirements.txt` and `.venv`, a port, and a practice-model answer in `shared/fake_model.py`.
4. Report the end of a game with `with_meta(view, {"game_ref", "outcome", "points", "effort"})`.
5. Gateway: add its URL to `proxy.SERVICES`, its paths to `proxy.ALLOWED_PATHS`, its outcomes and ranking rule to
   `results.py`. Nuxt: add its paths to `frontend/server/api/[...path].ts`, a card in `app/utils/games.ts` (icon,
   cabinet hero and props), a page, and a composable. New characters and props go in `app/utils/sprites.ts`.
6. Add `evals/cases/newgame.json` (20+ cases with attacks), a runner in `evals/run.py`, a scenario in `report.py`,
   a service in `docker-compose.yml`, `scripts/services.py` and `installer/launcher.py`.
7. Fill its column in `HARNESS.md`.

## Rules for collaborators

- **How to join:** fork the repository and open a pull request, or ask to be added as a collaborator.
- Work on a branch. **Never push straight to `main`**; `main` changes only through pull requests.
- Before every pull request run `python scripts/test_all.py` (tests and the eval harness must pass). CI runs them
  again, plus a docker compose smoke test; a failed safety case blocks the merge.
- **Never commit `.env`**, keys, databases, logs, virtual environments or `node_modules` (`.gitignore` covers them).
  Before pushing, search the history: `git log -p | findstr sk-` (Windows) or `git log -p | grep sk-`.
  A key that was ever pushed must be **revoked** with the provider, not just deleted.
- Keep the rule: the model writes words, code decides outcomes. A change that lets a model decide a score, an
  allergy or a winner will not be merged.
- Changing a prompt or model? Re-run `python evals/run.py --model real` and `python report.py --runs 20 --yes`.
