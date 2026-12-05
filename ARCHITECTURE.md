# Architecture

```
                     Developer build                                    Player build (installed)
 Browser ──HTTPS──> Caddy (optional) ──> Nuxt 4 server :3100          Browser ──> gateway :3100 (pages + /api)
                                          │ server/api/[...path].ts                 │
                                          ▼                                         ▼
                                     FastAPI gateway :8300  ── accounts, JWT, rate limits, leaderboards
                                          │  x-internal-secret, x-player-id, x-request-id
              ┌───────────────────────────┼────────────────────────────┐
              ▼                           ▼                            ▼
   Midnight Mansion :8301       Fridge Wars :8302             Quiz Showdown :8303
   LangChain + LangGraph        CrewAI                        Google ADK
   checkpointer ─┐              background jobs               parallel panel
                 ▼                    │                            │
   PostgreSQL (accounts, results,     └────────── model API (cloud, the only thing that leaves the computer)
   saved cases)  ·  Redis (rate-limit counts)       Player build: SQLite files + in-memory limits
```

- **One page, one front door.** The browser only ever calls `/api/...` on the site it loaded. In the Developer build
  the Nuxt server forwards allowed paths to the gateway; in the Player build the gateway serves the generated pages
  and `/api` from one local address. The page code is the same in both.
- **The gateway owns identity and limits.** It checks the JWT cookie and the rate limit, then forwards to the game
  with the player's public Game ID and a shared internal secret. Games trust only the gateway.
- **Each game is its own Python service with its own virtual environment** (and its own container or bundled
  program), so CrewAI, Google ADK and LangGraph never share packages.
- Games listen on `127.0.0.1` (Developer and Player builds). In Docker each service has its own network namespace,
  so games listen inside their container on the private `back` network; none of their ports are published, and
  only the gateway shares that network with them.

## The game screens

The Nuxt app runs in the browser only (`ssr: false`). The composables (`useAuth`, `useMystery`, `useKitchen`,
`useQuiz`) are the only code that calls `/api`; pages and components just draw what they return.

- **Pixel art from code.** `utils/pixel.ts` paints rows of characters onto a canvas and keeps the result as a
  `data:` image. That fits the content security policy (`img-src 'self' data:`), and the two pixel fonts are
  bundled with the app (`font-src 'self' data:`), so the page never fetches anything from another site.
- **Scaled worlds.** Each scene is laid out in small native pixels (mansion 432 x 240, kitchen 320 x 140, studio
  320 x 180) and blown up with one CSS `transform: scale`, with `image-rendering: pixelated` keeping the edges sharp.
- **One screen per game.** The game pages set `definePageMeta({ play: true })`. On a window at least 980 x 600 the
  page is exactly the window's height and never scrolls: the stage grows until it touches the sides or the top and
  bottom (a CSS size container, `.fit` in `main.css`), and the side panel (`PlayTabs`) scrolls inside itself. Smaller
  windows stack the stage and the panel and scroll as a normal page.
- **The screens only show what the server decided.** The mansion map turns a walk-up into the same `ask`,
  `search` or `files` call a button would make. The kitchen stage replays the job's progress lines one every
  1.4 seconds (a "director"), so even a fast kitchen is a show you can follow. The quiz counts down from the
  server's `seconds_left`; when it reaches zero the page waits 3 seconds (longer than the server's 2-second
  grace) before asking for the answer, so a timed-out round is always marked late and never scores.
- **Keyboard and screen readers.** Every map object is also a labelled button, quiz answers take keys 1-4 or
  A-D, and all animation stops when the system asks for reduced motion.

## The request path for one click

Example: the player asks the butler "Who asked for tea tonight?" in Midnight Mansion.

1. **Browser → Nuxt.** `useMystery().ask()` calls `streamApi('/api/games/mystery/games/<id>/ask', {suspect, question})`
   with `fetch(..., {credentials: 'include'})`. The browser attaches the `arcade_session` cookie (HttpOnly: the
   page's scripts cannot read it, so there is no token in `localStorage`).
2. **Nuxt server route** (`frontend/server/api/[...path].ts`): refuses any query string (400), checks the method
   and path against its allow-list (anything else is a 404 that never reaches the gateway), replaces the client's
   `X-Forwarded-For` with the real client address, adds `X-Proxy-Secret`, blanks any client-sent
   `x-internal-secret`/`x-player-id`, and forwards with `proxyRequest`. Cookies and the streamed body pass through.
3. **Gateway middleware** (`gateway/main.py`): new request ID (`req_…`), client IP (trusts `X-Forwarded-For` only
   with the proxy secret), refuses other-site `Origin` (403), non-JSON bodies (415), large bodies (413), adds
   security headers and `Cache-Control: no-store`.
4. **Who is it?** `security.current_player` reads the cookie, verifies the HS256 signature, expiry, required claims,
   that the token ID was not revoked, that the player still exists and that the token version matches (sign-out
   everywhere and password reset bump it). Otherwise 401.
5. **Allowed and within limits?** `proxy.allowed('mystery', 'games/<id>/ask', 'POST')` gives the tags
   `{action, model}`: `limits.take("action", game_id)` (30 per minute, sliding window in Redis) and
   `limits.take_daily_model_action(game_id)` (daily AI budget). Over a limit: 429 with `Retry-After`.
6. **Forward.** `proxy.forward` sends the body to `http://127.0.0.1:8301/games/<id>/ask` with `x-internal-secret`,
   `x-player-id: AR-XXXXXXXX` and `x-request-id`.
7. **Game service.** `from_gateway` checks the secret in constant time (403 otherwise). `Games.ask` cleans the
   question (control characters, length 200), checks the owner (another player's case is a 404), that the case is
   open and that questions remain, then runs one turn of the LangGraph graph: the router sends it to `interrogate`,
   which builds the suspect's prompt from public case data only and streams the model's words through LangGraph's
   stream writer. The checkpointer saves the new state.
8. **Back up the chain.** The game streams NDJSON lines: `token`… then an internal `_meta` line (tokens used,
   result if the game ended) and `done` with the new game view. The gateway reads and removes `_meta` (adds the
   tokens to the player's daily budget, records a finished game in `results`), and relays the rest. Nuxt passes the
   stream to the browser, which shows the reply word by word.

### Failure paths and what the player sees

| What goes wrong | Where it is caught | What the player sees |
|---|---|---|
| Not signed in, expired or tampered token | gateway `current_player` → 401 | Page tries one refresh (`/api/auth/refresh`, rotating the refresh token); if that fails, goes to the sign-in page |
| Too many requests | gateway `limits.take` → 429 + `Retry-After` | "Too many requests. Try again in N seconds." |
| Daily AI budget used | gateway → 429 | "You have used today's AI budget. Try again in N seconds." |
| Path not allowed | Nuxt allow-list, then gateway `proxy.allowed` → 404 | "There is nothing here." |
| Game service stopped | gateway `httpx.ConnectError` → 503 | "This game is not running right now. Try another game." The other games and sign-in keep working; the picker card shows it too (`/api/health`) |
| Game too slow | gateway timeout (60 s) → 504 | "The game took too long to answer. Try again." |
| Model fails or times out (Mystery) | node raises, LangGraph does not save the step → 503 or an `error` stream line | "The suspect is lost for words. Nothing was used up. Try again." Questions left unchanged |
| Model fails (Fridge Wars) | job marked `failed` | "The kitchen had a problem. Nothing was served. Try again." |
| Model fails (Quiz) | writer: round not started → 503; panel: contestants skipped | "Your score is safe. Try the round again." / the round still scores the player |
| Bad input | game service → 400/422 with one message | The message, e.g. "Keep it under 200 characters." |
| Crash inside a game | game → 500 `{error}`; gateway passes only code and message | "Something went wrong inside the game. Try again." No stack trace ever reaches the page |

## Endpoints (all through the gateway, under `/api`)

| Method and path | Who | Purpose |
|---|---|---|
| `GET /api/health` | anyone | Gateway and each game's health |
| `GET /api/config` | anyone | Password rules, whether reset is on |
| `POST /api/auth/register` | anyone | Create account `{email, username, password, password_again}` and sign in |
| `POST /api/auth/login` | anyone | `{email, password}` → cookies |
| `POST /api/auth/logout` | anyone | Revoke this session, clear cookies |
| `POST /api/auth/logout-all` | player | Sign out everywhere |
| `POST /api/auth/refresh` | refresh cookie | New access token, rotated refresh token |
| `POST /api/auth/forgot` | anyone | `{email}` → always the same reply |
| `POST /api/auth/reset` | reset link | `{token, password, password_again}` |
| `GET /api/me` | player | Username, Game ID, email |
| `POST /api/account/password` · `/username` · `/delete` | player | Need the current password |
| `GET /api/leaderboard/{mystery,kitchen,quiz}` | player | That game's top 10 and your rank |
| `GET /api/games/mystery/case` | player | Public case: suspects, rooms, weapons |
| `POST /api/games/mystery/games` · `GET …/games/latest` · `GET …/games/{id}` | player | New case, resume, view |
| `POST /api/games/mystery/games/{id}/ask` (streams) · `/search` · `/files` · `/accuse` · `/confirm` | player | Actions |
| `GET /api/games/kitchen/options` · `POST …/orders` · `GET …/orders/current` · `GET …/orders/{id}` | player | Allergy list, start a cooking job, poll it |
| `GET /api/games/quiz/topics` · `POST …/games` · `GET …/games/latest` · `GET …/games/{id}` · `POST …/games/{id}/round` · `POST …/games/{id}/answer` | player | Quiz |

Game services also have `GET /health` and `POST /internal/forget` (called by the gateway when an account is
deleted). Neither is reachable from the page.
