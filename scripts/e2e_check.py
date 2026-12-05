import json
import secrets
import sys
import time
import urllib.error
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:3100").rstrip("/")
FAILED = []


class Browser:
    def __init__(self):
        self.cookies = {}

    def call(self, method, path, body=None, headers=None, raw_cookie=None):
        data = json.dumps(body).encode() if body is not None else (b"{}" if method == "POST" else None)
        request = urllib.request.Request(BASE + path, data=data, method=method,
                                         headers={"content-type": "application/json", **(headers or {})})
        cookie = raw_cookie if raw_cookie is not None else "; ".join(f"{k}={v}" for k, v in self.cookies.items())
        if cookie:
            request.add_header("cookie", cookie)
        try:
            response = urllib.request.urlopen(request, timeout=120)
        except urllib.error.HTTPError as error:
            response = error
        for header in response.headers.get_all("set-cookie") or []:
            name, value = header.split(";")[0].split("=", 1)
            if value and "max-age=0" not in header.lower():
                self.cookies[name] = value
            else:
                self.cookies.pop(name, None)
        text = response.read().decode()
        kind = response.headers.get("content-type", "")
        if kind.startswith("application/x-ndjson"):
            body = [json.loads(line) for line in text.splitlines() if line.strip()]
        else:
            try:
                body = json.loads(text) if text else {}
            except json.JSONDecodeError:
                body = {"raw": text[:200]}
        return response.status, body, response.headers


def check(name, condition, detail=""):
    print(f"  {'ok  ' if condition else 'FAIL'} {name}" + ("" if condition else f"  ({detail})"))
    if not condition:
        FAILED.append(name)


def main():
    tag = secrets.token_hex(3)
    password = "Arcade-Test-" + secrets.token_hex(4)
    ana, ben = Browser(), Browser()
    print(f"Checking {BASE}")
    status, body, headers = ana.call("GET", "/api/health")
    check("health answers", status == 200 and all(body.get("games", {}).values()), body)
    status, body, headers = ana.call("POST", "/api/auth/register", {"email": f"ana{tag}@example.com", "username": f"ana_{tag}",
                                                                   "password": password, "password_again": password})
    check("register", status == 200, body)
    cookies = headers.get_all("set-cookie") or []
    check("cookie is HttpOnly, Secure and SameSite", cookies and all(all(f in c.lower() for f in ("httponly", "secure", "samesite")) for c in cookies), cookies)
    check("no password or hash in the reply", password not in json.dumps(body) and "argon2" not in json.dumps(body))
    status, body, _ = ben.call("POST", "/api/auth/register", {"email": f"ben{tag}@example.com", "username": f"ben_{tag}",
                                                              "password": password, "password_again": password})
    check("second player", status == 200, body)
    status, body, _ = Browser().call("POST", "/api/games/mystery/games")
    check("signed-out game call is 401", status == 401, status)
    status, body, _ = ana.call("GET", "/api/me?token=x")
    check("query strings are refused", status == 400, status)

    status, game, _ = ana.call("POST", "/api/games/mystery/games")
    check("mystery: new case", status == 200 and game.get("status") == "playing", game)
    status, lines, _ = ana.call("POST", f"/api/games/mystery/games/{game['id']}/ask", {"suspect": "s4", "question": "Who asked for tea tonight?"})
    check("mystery: reply streams", status == 200 and sum(1 for l in lines if l.get("type") == "token") > 3, lines[:2])
    check("mystery: internal meta never reaches the page", all(l.get("type") != "_meta" for l in lines))
    status, view, _ = ben.call("GET", f"/api/games/mystery/games/{game['id']}")
    check("mystery: another player cannot open my case", status == 404, status)
    ana.call("POST", f"/api/games/mystery/games/{game['id']}/search", {"room": "r2"})
    status, view, _ = ana.call("POST", f"/api/games/mystery/games/{game['id']}/accuse", {"suspect": "s2", "weapon": "w2"})
    check("mystery: asks 'Are you sure?'", view.get("status") == "confirm", view.get("status"))
    status, view, _ = ana.call("POST", f"/api/games/mystery/games/{game['id']}/confirm", {"confirm": True})
    check("mystery: solved", view.get("status") == "won", view.get("status"))

    status, order, _ = ben.call("POST", "/api/games/kitchen/orders", {"ingredients": ["rice", "chicken", "spinach", "garlic", "carrot"], "allergies": [], "servings": 2})
    check("kitchen: order accepted", status == 200, order)
    for _ in range(100):
        status, order, _ = ben.call("GET", f"/api/games/kitchen/orders/{order['id']}")
        if order.get("finished"):
            break
        time.sleep(0.2)
    check("kitchen: dish served", order.get("status") == "served", order.get("status"))

    status, quiz, _ = ana.call("POST", "/api/games/quiz/games", {"topic": "Malaysia"})
    for _ in range(5):
        status, view, _ = ana.call("POST", f"/api/games/quiz/games/{quiz['id']}/round")
        check("quiz: question without the key", "correct" not in json.dumps(view.get("question", {})))
        status, view, _ = ana.call("POST", f"/api/games/quiz/games/{quiz['id']}/answer", {"choice": 0})
    check("quiz: five rounds finish", view.get("status") == "finished", view.get("status"))

    time.sleep(0.2)
    boards = {game: ana.call("GET", f"/api/leaderboard/{game}")[1] for game in ("mystery", "kitchen", "quiz")}
    check("boards: mystery shows only ana", [r["username"] for r in boards["mystery"]["top"]] == [f"ana_{tag}"], boards["mystery"]["top"])
    check("boards: kitchen shows only ben", [r["username"] for r in boards["kitchen"]["top"]] == [f"ben_{tag}"], boards["kitchen"]["top"])
    check("boards: no emails", "example.com" not in json.dumps(boards))
    status, body, _ = ana.call("POST", "/api/leaderboard/quiz", {"points": 9999})
    check("boards: the page cannot post a score", status in (404, 405), status)

    session = ana.cookies.get("arcade_session", "")
    head, payload, signature = session.split(".")
    forged = f"{head}.{payload[:-2] + ('A' if payload[-2] != 'A' else 'B') + payload[-1]}.{signature}"
    status, _, _ = Browser().call("GET", "/api/me", raw_cookie=f"arcade_session={forged}")
    check("tampered token refused", status == 401, status)
    attacker = Browser()
    codes = [attacker.call("POST", "/api/auth/login", {"email": f"ana{tag}@example.com", "password": f"wrong-{i}-password"})[0] for i in range(6)]
    status, body, headers = attacker.call("POST", "/api/auth/login", {"email": f"ana{tag}@example.com", "password": "wrong-7-password"})
    check("sixth wrong password gets 429 with Retry-After", codes[5] == 429 and headers.get("retry-after"), codes)
    status, body, headers = ana.call("GET", "/api/me")
    check("security headers", headers.get("x-content-type-options") == "nosniff" and headers.get("cache-control") == "no-store", dict(headers))
    status, page, headers = Browser().call("GET", "/login")
    check("page has security headers", headers.get("x-frame-options") == "DENY", dict(headers))
    ana.call("POST", "/api/auth/logout")
    status, _, _ = Browser().call("GET", "/api/me", raw_cookie=f"arcade_session={session}")
    check("signed-out token refused", status == 401, status)
    print("\nRESULT:", "PASS" if not FAILED else f"FAIL ({len(FAILED)}): {', '.join(FAILED)}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
