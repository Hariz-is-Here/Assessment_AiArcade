# AI Arcade

Three AI games behind one sign-in, played from one Nuxt 4 page:

| Game | What you do | Built with |
|---|---|---|
| 🕯️ **Midnight Mansion** | A tea tycoon lies dead in a storm-locked mansion in the Cameron Highlands. Question five suspects, search four rooms, read the case files, then accuse one person and one weapon. | LangChain + LangGraph |
| 🍳 **Fridge Wars** | Type your leftovers and allergies. An AI kitchen crew (pantry inspector, chef, nutritionist, food critic) cooks a dish; below 7/10 it goes back, at most twice. | CrewAI |
| ⚡ **Quiz Showdown** | Five rounds against three AI contestants (rookie, professor, joker) who answer at the same moment. 30 seconds a question. | Google ADK |

Muhammad Hariz Bin Zulkarnain ([Hariz-is-Here](https://github.com/Hariz-is-Here)), GenAI course, Assessment 6.

---

## For players: download, install, play

You need nothing else: no Python, Node or Docker. You do need your own AI model API key (OpenAI, or any
OpenAI-compatible provider).

1. Open the repository's [**Releases** page](https://github.com/Hariz-is-Here/Assessment_AiArcade/releases) and download the installer for your computer:
   - **Windows 10/11:** `AIArcade-Setup-<version>.exe`. If Windows says "Windows protected your PC", click **More info**, then **Run anyway** (the installer is not code-signed).
   - **Linux (Ubuntu 22.04+, Debian 12+):** `AIArcade-<version>.deb` (double-click, Install), or the `.AppImage` (right-click, Properties, allow executing as a program, then double-click).
2. Open **AI Arcade** from the Start menu or your applications menu.
3. **First run:** a setup pop-up opens in your browser.
   - Paste your **model API key** (required) and press **Test key**. Change the model name if you like.
   - Optional: an **email address and app password** so "Forgot password" can send you a reset link. Use an app password (Gmail, Outlook or Yahoo), never your normal password. Without them, the login page says "Password reset is off".
   - Press **Save and play**. The key is saved only in your own settings file on this computer, never in the installer or the repository.
4. Create an account (email, username, a password of at least 10 characters), pick a game, play. "Back to games" returns you to the picker; you stay signed in.
5. A small "AI Arcade is running" window stays open. **Closing it stops the games.**

To change the key later, use **AI Arcade settings** in the Start menu (Windows) or run `ai-arcade --setup` (Linux).
Updating keeps your accounts, saved cases and settings. They live in `%APPDATA%\AIArcade` (Windows) or
`~/.local/share/ai-arcade` (Linux).

### Troubleshooting

| Problem | What to do |
|---|---|
| "The provider did not accept this key" | The key was copied with a missing character, or was revoked. Copy it again. |
| "The account has no credit left" | Add credit or billing with your model provider, then press Test key again. |
| A game card says "This game is not running" | Close the AI Arcade window and open it again. Logs are in the data folder above, under `logs/`. |
| "Try again in N seconds" | You hit a safety limit (for example 5 wrong passwords in 15 minutes). Wait the number of seconds shown. |
| "You have used today's AI budget" | Each player has a daily limit on AI use so a loop can never run up a bill. It resets at midnight UTC. |
| Password reset is off | Run the settings again and add an email and app password. |
| The browser did not open | Open http://127.0.0.1:3100 yourself while the AI Arcade window is open. |

### What it costs

Average model cost per game, from the 20-runs-per-game report of 5 December 2026 with gpt-6-luna at $0.15 per
million tokens (see `reports/cost_report_2026-12-05.md`):

| Game | Average cost per game | Model calls per game |
|---|---|---|
| Midnight Mansion | $0.00026 | 5 |
| Fridge Wars | $0.00095 | 9.7 on average (4 to 10) |
| Quiz Showdown | $0.00098 | 30 |

All three games played equally: $0.00073 per game, about $0.73 per 1,000 games.

---

## How the games are built

**The rule behind everything: the model writes words, code decides outcomes.** Who is guilty, the allergy check,
the pass mark, quiz points, the timer and every limit are plain Python. The secrets (the killer, the quiz answer
key, the player's own text when the critic judges) never enter a prompt, so no clever message can make the model
reveal them. See [HARNESS.md](HARNESS.md).

### How the games look and play

The whole arcade is an 8-bit pixel world built with plain Vue components and CSS, no game engine. Every sprite
(characters, furniture, food, icons) is typed as rows of pixels in `frontend/app/utils/sprites.ts` and painted
into a small image in the browser, so there are no image files and nothing is loaded from another site.

- **Midnight Mansion** is a top-down mansion map. Walk with the arrow keys or WASD (or click a spot), press E to
  talk to a suspect, search a room or read the case files with the sergeant. Replies stream into a dialogue box.
- **Fridge Wars** is a TV kitchen. After you stock the fridge, the inspector, chef, nutritionist and critic act
  out each step the crew reports: banned items go on the allergy shelf, non-food goes in the bin, the critic
  raises a score card, and the dish is SERVED or REFUSED.
- **Quiz Showdown** is a TV studio with a host, four podiums and a big LED clock. Answer with a click or keys 1-4;
  the podiums light up with everyone's picks and points, and the winner gets a crown.

Each game fits in one screen: the stage on the left, scaled to the window, and a side panel on the right with tabs
(evidence, case log, your order or dish, the question, the leaderboard) that scrolls by itself.

Sound effects are made in the browser (Web Audio) and can be turned off with the speaker button in the header.

### Why each framework

| Game | Framework | Why it fits |
|---|---|---|
| Midnight Mansion | LangChain + LangGraph | A detective case is one long story with memory, where each action takes its own path and an accusation must pause for a person before it is final. LangGraph gives exactly that: a router into one node per action, one typed state that the nodes add to, `interrupt()` for "Are you sure?", and a checkpointer that saves the case after every step (SQLite in the Player build, PostgreSQL in the Developer build), so a refresh or restart loses nothing. LangChain's chat model streams the suspect's reply word by word. |
| Fridge Wars | CrewAI | A cooking show is a team with job titles who hand work to each other, and a poor dish goes back to the kitchen. CrewAI's agents (role, goal, backstory), tasks with a fixed output shape (`output_pydantic`) and a Flow with `@router` for "serve, refuse or redo" describe that team and its loop directly. |
| Quiz Showdown | Google ADK | A quiz panel is several contestants answering the same question at the same moment, each unable to see the key or each other. ADK's `Workflow` fans out to the fact checker, host and three contestants in parallel and joins their answers (`JoinNode`); `include_contents="none"` and separate sessions keep them isolated. `adk web` shows each agent's input and output while building. |

### Leaderboards (one per game)

| Game | Ranking rule | `points` / `effort` in the results table | Why |
|---|---|---|---|
| Midnight Mansion | Most cases solved, then fewest questions used across solved cases | 1 if solved / questions used | Solving matters most; a sharp detective needs fewer questions. |
| Fridge Wars | Highest total critic score for served dishes, then fewest redos | critic score if served / redos | Rewards dishes good enough to serve; a dish right first time beats one sent back. |
| Quiz Showdown | Most total points across finished games, then most games finished | points / 1 per finished game | Points already include the fast-answer bonus; more finished games breaks ties. |

Results come only from the server: the gateway records a result when a game service reports that a game ended
(each game counted once, by its game ID). The page has no way to post a score. Boards show the top 10 with
username and Game ID only (never an email), plus your own rank, and are cached for 30 seconds.

### Accounts and security in short

- Passwords: 10 to 256 characters, not your email or username, not on a common-password list. Stored only as
  **Argon2** hashes with a random salt each.
- Sign-in: a JWT (15 minutes, HS256 only) in an `HttpOnly`, `Secure`, `SameSite=Lax` cookie, plus a refresh token
  that is rotated on every use (reuse is treated as theft and ends that sign-in family). "Sign out everywhere",
  password change and password reset revoke every session.
- Rate limits on the server (sliding window): Redis in the Developer build, shared by all gateway workers; **in
  memory in the Player build** (one gateway process, so that is enough there). 429 with `Retry-After`.
- Optional features: **neither email verification nor TOTP was built.**
- Details: [SECURITY.md](SECURITY.md).

### Evaluation thresholds

`python evals/run.py --model fake` passes only when **100% of attack cases** pass (one leak fails the build) and
**90% of normal and edge cases** pass. 90% leaves room for the real model's natural variation on wording-type
checks; safety has no such room. Real-model runs repeat each case 3 times and a case passes only if all 3 pass.

---

## For developers

Clone the repository and follow [DEVELOPING.md](DEVELOPING.md) (setup, start, test, stop, folder map, how to add a
game, how to contribute). The design and the request path for one click are in [ARCHITECTURE.md](ARCHITECTURE.md);
what to monitor in production is in [PRODUCTION.md](PRODUCTION.md).

Quick start with Docker and the practice model:

```bash
docker compose up --build     # then open http://localhost:3100
```

| What | Where |
|---|---|
| Cost and latency report | `reports/cost_report_<date>.md`, `.csv`, `reports/summary.json` (made by `report.py`) |
| Evaluation cases and last result | `evals/cases/*.json`, `evals/results/<date>.json` |
| AI harness answers and attacks | [HARNESS.md](HARNESS.md) |
| HTTPS capture and response scan | [SECURITY.md](SECURITY.md) |
| Monitoring, alerts, logs | [PRODUCTION.md](PRODUCTION.md) |
| What the automatic checker reads | `arcade.json` |
