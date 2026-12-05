# Security

## Private traffic: HTTPS

| Rule | What was done |
|---|---|
| HTTPS for anything that crosses a network | Day-to-day coding uses `http://localhost` (never leaves the computer). For the transport test and the demo, Caddy runs in front of the Nuxt server with a local certificate: `caddy run --config Caddyfile`, then https://arcade.localhost. Caddy redirects `http://` to `https://` by itself. The Nuxt server and the gateway send `Strict-Transport-Security: max-age=31536000; includeSubDomains` (browsers ignore it on plain `http://localhost`, so development still works). Only the `reverse_proxy` directive is used. |
| Safe cookies | `arcade_session` (access JWT, 15 min, path `/`) and `arcade_refresh` (rotated, 7 days, path `/api/auth` only) are both `HttpOnly; Secure; SameSite=Lax`. Tests: `test_cookie_flags`; browser check shows `('arcade_session', httpOnly=True, secure=True, sameSite='Lax')`. |
| Nothing secret in an address | The gateway and the Nuxt proxy refuse any `/api` address with a query string (400). Passwords, tokens and emails travel only in JSON bodies or the cookie header. The reset link puts its single-use token after `#` (`/reset-password#token=...`), which browsers never send to a server or in a Referer header; the page posts it in the body and removes it from the address bar. Tests: `test_query_strings_are_refused`, `test_reset_link_lasts_30_minutes_and_keeps_token_out_of_query`. |
| Responses carry only what the page needs | No password, password hash, token hash, internal secret, model key, killer, quiz key, other player's email or stack trace in any response. Game errors are reduced to `{error: {code, message}}`; the internal `_meta` block is stripped by the gateway. Tests: `test_every_response_is_free_of_secrets`, `test_game_errors_use_one_shape_and_hide_internals`, `test_public_case_hides_secrets`, `test_view_never_contains_the_key_before_the_round_ends`. |
| No caching of private data | Every `/api` response has `Cache-Control: no-store`. |
| Between services | Games listen on `127.0.0.1` and refuse any call without the internal secret (constant-time compare, 403). In Docker, game ports are not published and only the gateway shares their network. If the services ever run on separate machines, TLS between them is required. Tests: `test_calls_without_the_gateway_secret_are_refused` (each game). |
| Do not invent your own scheme | No JavaScript encryption in the page: TLS does that job. |
| Know the limit | A player can read their own traffic in the browser's developer tools, which is exactly why the killer, the quiz key and the critic's isolation are enforced on the server and never sent to the page. |
| Other headers | `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Permissions-Policy`, `Cross-Origin-Opener-Policy`, and a Content-Security-Policy (`default-src 'self'`, `frame-ancestors 'none'`) on pages; `default-src 'none'` on API answers. POSTs from another site's `Origin` are refused (403), and form posts (non-JSON) are refused (415). |

## Prove it: HTTP versus HTTPS capture

Captured on 5 December 2026 on Windows 11 with Wireshark 5.0.0 (Npcap loopback capture), Caddy 2.11.9 and a
Chromium 158 browser, signing in with a throwaway account made for this test. To repeat it:

1. Start the arcade (`python scripts/start.py`) and Caddy (`caddy run --config Caddyfile`; run `caddy trust` once).
2. Open Wireshark (the Windows installer offers **Npcap**: tick it, it is needed to capture `localhost`) and capture
   the **Adapter for loopback traffic capture** interface. Use a throwaway test account: its password ends up in
   the first screenshot.
3. Display filter `tcp.port == 3100 && http.request.method == "POST"`. Sign in at **http://localhost:3100**.
   Right-click the `POST /api/auth/login` packet, Follow, HTTP Stream: the password is readable. Save the
   screenshot as `docs/capture-http.png`.
4. Sign out, change the display filter to `tcp.port == 443 || udp.port == 443` (Caddy also speaks HTTP/3 over
   UDP), and sign in at **https://arcade.localhost**. Only TLS or QUIC records appear, and Edit, Find Packet,
   String "password" finds nothing. Save it as `docs/capture-https.png`.
   Leave port 3100 out of this filter: Caddy hands the request to Nuxt over plain HTTP on `127.0.0.1:3100`, a hop
   that never leaves the computer (the brief allows `localhost`), so it would show the password even though the
   browser's traffic was encrypted.

| Capture | Screenshot | What it shows |
|---|---|---|
| Sign-in over plain HTTP (localhost:3100) | [`docs/capture-http.png`](docs/capture-http.png) | Follow HTTP Stream on `POST /api/auth/login`: the body `{"email":"hariz.demo@example.com","password":"12345qwert"}` is readable by anyone who can see the traffic |
| Sign-in over HTTPS (arcade.localhost via Caddy) | [`docs/capture-https.png`](docs/capture-https.png) | The same sign-in on port 443 is only TLSv1.3 "Application Data", and searching every packet's bytes for `12345qwert` ends with Wireshark's "No packet contained that string in its converted data." |

In the HTTP screenshot the `Cookie:` values are blacked out: the browser also sent cookies that other apps on the
same computer had set for `localhost`, and those must not be published. The arcade's own request and the password
are left untouched.

**Sign-in over plain HTTP: the password is readable**

![Wireshark, Follow HTTP Stream on POST /api/auth/login over http://localhost:3100](docs/capture-http.png)

**Sign-in over HTTPS through Caddy: only encrypted records, the password is not found**

![Wireshark, port 443 traffic for the same sign-in at https://arcade.localhost, packet-bytes search for the password](docs/capture-https.png)

## Response scan test result

`gateway/tests/test_games.py::test_every_response_is_free_of_secrets` calls register, me, config, login (right and
wrong), forgot, refresh, a game action, a leaderboard, an unknown path and a malformed body, and checks every
response body for the Argon2 hash prefix, the internal secret, the JWT secret, the proxy secret, the words
`Traceback`, `token_hash`, `password_hash`, the test password and the emailed reset token, plus the headers
`Cache-Control: no-store`, `nosniff` and HSTS. Result: **passed** (part of 76 gateway tests passing, plus 3 Redis
tests when Redis is available). `scripts/e2e_check.py` repeats the important checks through the real front door
(Nuxt and the gateway): **30 of 30 checks passed**, on the SQLite build, on PostgreSQL with Redis, and on the
packaged Player build.

## Accounts

- Passwords are hashed with **Argon2id** (`argon2-cffi` defaults, random 16-byte salt each), compared in constant
  time, never stored, logged, emailed or returned (`test_password_stored_only_as_argon2_hash`,
  `test_password_and_hash_never_returned_or_logged`).
- One message for a wrong email or a wrong password, and the same time: an unknown email still verifies a dummy
  Argon2 hash (`test_wrong_password_and_unknown_email_look_the_same`, `test_sign_in_takes_the_same_time_for_unknown_email`).
- Forgot password always answers "If that email has an account, a link is on its way"; the email is sent in the
  background so the answer takes the same time either way. The token is 32 random bytes, only its SHA-256 is stored,
  valid 30 minutes, used once; a reset signs out every session.
- JWT: HS256 only (`none` and other algorithms refused), secret of at least 32 bytes from `.env` (the gateway refuses
  to start otherwise), claims `sub`, `iat`, `exp`, `jti`, `role`, `ver`, no email inside. Each call checks
  signature, expiry, revocation (`jti` list and per-player token version) and that the player still exists.
- Rate limits are enforced on the server with a sliding window (Redis Lua script, shared by every gateway worker;
  Redis keys hold a hash of the IP and email, never the email). Login counts failures per IP and email (5 per
  15 minutes) and per IP (30). `X-Forwarded-For` is trusted only together with the Nuxt proxy's secret.

## Versions: why they matter

The proxy in front of the app is part of the security. Caddy's GitHub Security Advisories (checked 3 December 2026):

| Published | Severity | Problem | Fixed in | Affects us? |
|---|---|---|---|---|
| 2026-06-08 | High (CVE-2026-52844) | On Windows, `file_server` could serve blocked files via an encoded backslash | 2.11.4 | No: `file_server` is not used, but the pin avoids it anyway |
| 2026-10-13 | Low (CVE-2026-55458) | Hop-by-hop headers leaked through the proxy | 2.11.5 | **Yes**, we use `reverse_proxy`: fixed by the pin |
| 2026-11-04 | High and medium (five advisories) | `file_server`, `rewrite`, `file` matcher and `php_fastcgi` path bypasses; private keys exposed when the data folder fell back to `./caddy` | 2.11.8 | Only the key exposure could matter on a misconfigured machine; fixed by the pin |

**Decision: pin Caddy 2.11.9 or newer** (the first release after the 2.11.8 fixes) and use only `reverse_proxy`.

## Dependency audits (run 4 December 2026)

| Tool | Scope | Result | What was done |
|---|---|---|---|
| `pip-audit -r gateway/requirements.txt` | FastAPI, SQLAlchemy, argon2-cffi, PyJWT, redis, psycopg | No known vulnerabilities | Versions pinned with `==` |
| `pip-audit -r mystery/requirements.txt` | LangGraph 1.2.25, LangChain core 1.9.0, langchain-openai 1.8.6, checkpointers | No known vulnerabilities | Pinned |
| `pip-audit -r kitchen/requirements.txt` | CrewAI 1.15.49 and its dependencies | No known vulnerabilities | Pinned; CrewAI's automatic memory (LanceDB) switched off and left out of the installer |
| `pip-audit -r quiz/requirements.txt` | Google ADK 2.16.0, LiteLLM 1.112.1 | No known vulnerabilities | Pinned; LiteLLM's proxy server is not used and is left out of the installer |
| `npm audit --omit=dev` (frontend) | Nuxt 4.7.1 and its tree | First run: 1 high (`tar` < 8.0.2, path and symlink issues) and 9 moderate (`minimatch` ≤ 11.0.7 via `archiver`/`readdir-glob`), all build-time tools inside Nitro's bundler | Added npm `overrides` for `tar ^8.1.2` and `minimatch ^11.0.10`; rebuilt and regenerated successfully; audit now **0 vulnerabilities** |

Advisory pages read before hand-in: Caddy, Nuxt and Nitro, FastAPI and Starlette, LangChain/LangGraph, CrewAI,
Google ADK and LiteLLM (GitHub Security Advisories for each repository). CI runs `pip-audit` and `npm audit` on
every push (`.github/workflows/ci.yml`).

## Secrets in the repository

- `.env` is in `.gitignore`; `.env.example` lists every setting name with no value.
- `docker compose` needs no `.env`: the `init-secrets` container makes random secrets in a private volume on first
  start (database and Redis passwords included).
- The Player build keeps the model key in the player's own `settings.json` (owner-only permissions) and makes its own
  signing secrets on first run; `installer/build.py` and the release workflow refuse to package any `.env`, settings
  file, database or anything that looks like an API key.
- Before every push: `git log -p | grep sk-` (or `findstr sk-` on Windows). A leaked key must be revoked.
