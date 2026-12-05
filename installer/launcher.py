import json
import os
import secrets
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

APP = "AI Arcade"
PORT = 3100
SERVICES = ["mystery", "kitchen", "quiz", "gateway"]
DEFAULT_MODEL = "gpt-6-luna"
PRACTICE = os.environ.get("AIARCADE_PRACTICE_MODEL") == "1"
HERE = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
BUNDLE = HERE if (HERE / "services").is_dir() else HERE.parent / "dist" / "AIArcade"


def data_dir():
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
        folder = base / "AIArcade"
    else:
        folder = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "ai-arcade"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def private_write(path, data):
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def load_settings():
    path = data_dir() / "settings.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def load_secrets():
    path = data_dir() / "secrets.json"
    try:
        values = json.loads(path.read_text(encoding="utf-8"))
        if all(len(values.get(k, "")) >= 32 for k in ("jwt", "internal", "proxy")):
            return values
    except (OSError, json.JSONDecodeError):
        pass
    values = {k: secrets.token_urlsafe(48) for k in ("jwt", "internal", "proxy")}
    private_write(path, values)
    return values


def test_key(api_key, model, base_url=""):
    base = (base_url or "https://api.openai.com/v1").rstrip("/")
    body = json.dumps({"model": model, "messages": [{"role": "user", "content": "Reply with the word OK."}],
                       "max_completion_tokens": 5}).encode()
    request = urllib.request.Request(base + "/chat/completions", data=body, method="POST",
                                     headers={"content-type": "application/json", "authorization": f"Bearer {api_key}"})
    try:
        with urllib.request.urlopen(request, timeout=30):
            return True, "The key works."
    except urllib.error.HTTPError as error:
        reason = {401: "The provider did not accept this key. Check it was copied fully.",
                  403: "This key is not allowed to use that model.", 404: "The provider does not know that model name.",
                  429: "The account has no credit left, or is busy. Check your billing, then try again."}
        return False, reason.get(error.code, f"The provider answered with error {error.code}.")
    except (urllib.error.URLError, TimeoutError):
        return False, "Could not reach the provider. Check your internet connection."


SETUP_PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>AI Arcade setup</title>
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="no-referrer"><style>
body{margin:0;min-height:100vh;display:grid;place-items:center;background:#0d0b1f;color:#f3f0ff;font:16px/1.5 system-ui,Segoe UI,sans-serif}
.box{background:#1c1838;border:1px solid #3a3366;border-radius:18px;padding:28px;max-width:470px;width:calc(100% - 40px);box-shadow:0 20px 60px #0008}
h1{margin:0 0 6px;font-size:1.6rem;color:#ff3d81}label{display:block;font-weight:600;margin:14px 0 6px}
input{width:100%;box-sizing:border-box;padding:11px;border-radius:10px;border:1px solid #3a3366;background:#0f0c24;color:#f3f0ff;font:inherit}
.hint{color:#a9a2d6;font-size:.9rem;margin:6px 0 0}button{font:600 1rem system-ui;border:0;border-radius:10px;padding:11px 16px;cursor:pointer}
.go{background:#38e8ff;color:#120f26}.ghost{background:transparent;color:#f3f0ff;box-shadow:0 0 0 1px #3a3366 inset}
.row{display:flex;gap:10px;margin-top:18px;flex-wrap:wrap}.msg{margin-top:12px;padding:10px;border-radius:10px;display:none}
.ok{display:block;background:#57f2a51a;color:#c9ffe4}.bad{display:block;background:#ff5c6c1a;color:#ffd0d5}
details{margin-top:14px;color:#a9a2d6}</style></head><body><form class="box" id="f">
<h1>Welcome to AI Arcade</h1><p class="hint">The games need an AI model key (an OpenAI-compatible API key). It stays on this computer, in your own settings file.</p>
<label for="key">Model API key (required)</label><input id="key" type="password" autocomplete="off" required>
<label for="model">Model name</label><input id="model" value="__MODEL__">
<details><summary>Another provider?</summary><label for="base">API address (leave empty for OpenAI)</label><input id="base" placeholder="https://api.openai.com/v1"></details>
<label for="mail">Email for Forgot password (optional)</label><input id="mail" type="email" autocomplete="off">
<label for="mpass">Email app password (optional)</label><input id="mpass" type="password" autocomplete="off">
<p class="hint">Use an app password (Gmail, Outlook or Yahoo), not your normal password. Without these, password reset is off.</p>
<div class="row"><button type="button" class="ghost" id="test">Test key</button><button class="go" id="save">Save and play</button></div>
<div class="msg" id="msg"></div></form><script>
const T="__TOKEN__",m=document.getElementById('msg');
function show(ok,t){m.className='msg '+(ok?'ok':'bad');m.textContent=t}
function body(){return JSON.stringify({token:T,key:key.value.trim(),model:model.value.trim(),base:base.value.trim(),mail:mail.value.trim(),mpass:mpass.value})}
async function post(p){const r=await fetch(p,{method:'POST',headers:{'content-type':'application/json'},body:body()});return r.json()}
test.onclick=async()=>{show(true,'Testing...');const r=await post('/setup/test');show(r.ok,r.message)};
f.onsubmit=async(e)=>{e.preventDefault();show(true,'Saving...');const r=await post('/setup/save');show(r.ok,r.message);
if(r.ok){const wait=async()=>{try{const h=await fetch('/api/health');if(h.ok){location.href='/login';return}}catch(_){}setTimeout(wait,800)};setTimeout(wait,1500)}};
</script></body></html>"""


class Setup:
    def __init__(self, port):
        self.port = port
        self.token = secrets.token_urlsafe(24)
        self.done = threading.Event()
        setup = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def reply(self, status, body, kind="application/json"):
                data = body.encode() if isinstance(body, str) else json.dumps(body).encode()
                self.send_response(status)
                for name, value in (("content-type", kind), ("cache-control", "no-store"), ("x-frame-options", "DENY"),
                                    ("x-content-type-options", "nosniff"), ("referrer-policy", "no-referrer")):
                    self.send_header(name, value)
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                if self.path.startswith("/api/health"):
                    return self.reply(503, {"ok": False})
                page = SETUP_PAGE.replace("__TOKEN__", setup.token).replace("__MODEL__", DEFAULT_MODEL)
                self.reply(200, page, "text/html; charset=utf-8")

            def do_POST(self):
                origin = self.headers.get("origin", "")
                if origin not in (f"http://127.0.0.1:{setup.port}", f"http://localhost:{setup.port}"):
                    return self.reply(403, {"ok": False, "message": "Wrong origin."})
                try:
                    form = json.loads(self.rfile.read(min(int(self.headers.get("content-length") or 0), 8192)))
                except (ValueError, json.JSONDecodeError):
                    return self.reply(400, {"ok": False, "message": "Bad request."})
                if not secrets.compare_digest(str(form.get("token", "")), setup.token):
                    return self.reply(403, {"ok": False, "message": "Reload the page and try again."})
                key, model, base = form.get("key", ""), form.get("model") or DEFAULT_MODEL, form.get("base", "")
                if len(key) < 10:
                    return self.reply(200, {"ok": False, "message": "Paste your model API key first."})
                ok, message = test_key(key, model, base)
                if self.path == "/setup/test" or not ok:
                    return self.reply(200, {"ok": ok, "message": message})
                settings = {"llm_api_key": key, "llm_model": model, "llm_base_url": base,
                            "mail_user": form.get("mail", ""), "mail_password": form.get("mpass", "")}
                private_write(data_dir() / "settings.json", settings)
                self.reply(200, {"ok": True, "message": "Saved. Starting the arcade..."})
                setup.done.set()

        self.server = ThreadingHTTPServer(("127.0.0.1", port), Handler)

    def run(self):
        thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        webbrowser.open(f"http://127.0.0.1:{self.port}/")
        self.done.wait()
        time.sleep(0.5)
        self.server.shutdown()
        self.server.server_close()


def free_port(preferred=0):
    for port in (preferred, 0):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            if sys.platform != "win32":
                probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                probe.bind(("127.0.0.1", port))
            except OSError:
                continue
            return probe.getsockname()[1]
    raise RuntimeError("No free port on this computer.")


def kill_with_launcher():
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes

    class LIMITS(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD)]

    class IO(ctypes.Structure):
        _fields_ = [(name, ctypes.c_uint64) for name in ("r", "w", "o", "rb", "wb", "ob")]

    class EXTENDED(ctypes.Structure):
        _fields_ = [("BasicLimitInformation", LIMITS), ("IoInfo", IO), ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                    ("PeakJobMemoryUsed", ctypes.c_size_t)]

    kernel = ctypes.windll.kernel32
    job = kernel.CreateJobObjectW(None, None)
    info = EXTENDED()
    info.BasicLimitInformation.LimitFlags = 0x2000
    kernel.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info))
    return job


def die_with_parent():
    try:
        import ctypes
        ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, signal.SIGTERM)
    except (OSError, AttributeError):
        pass


def service_command(name):
    exe = BUNDLE / "services" / name / (name + (".exe" if sys.platform == "win32" else ""))
    if exe.exists():
        return [str(exe)]
    source = Path(__file__).resolve().parents[1] / name
    python = source / ".venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    return [str(python if python.exists() else sys.executable), str(source / "main.py")]


def start_services(settings, keys, port):
    folder = data_dir()
    logs = folder / "logs"
    logs.mkdir(exist_ok=True)
    ports = {"mystery": free_port(8301), "kitchen": free_port(8302), "quiz": free_port(8303)}
    pages = BUNDLE / "pages"
    mail = settings.get("mail_user", "")
    common = {
        "ARCADE_ENV_FILE": str(folder / "no.env"), "ARCADE_DATA_DIR": str(folder), "LOG_DIR": str(logs),
        "JWT_SECRET": keys["jwt"], "INTERNAL_SECRET": keys["internal"], "PROXY_SECRET": keys["proxy"],
        "LLM_PROVIDER": "fake" if PRACTICE else "openai", "LLM_MODEL": settings.get("llm_model") or DEFAULT_MODEL,
        "LLM_API_KEY": settings.get("llm_api_key", ""), "LLM_BASE_URL": settings.get("llm_base_url", ""),
        "DATABASE_URL": f"sqlite:///{(folder / 'arcade.db').as_posix()}", "MYSTERY_DB_URL": "", "REDIS_URL": "",
        "MYSTERY_URL": f"http://127.0.0.1:{ports['mystery']}", "KITCHEN_URL": f"http://127.0.0.1:{ports['kitchen']}",
        "QUIZ_URL": f"http://127.0.0.1:{ports['quiz']}", "MYSTERY_PORT": str(ports["mystery"]),
        "KITCHEN_PORT": str(ports["kitchen"]), "QUIZ_PORT": str(ports["quiz"]), "GATEWAY_HOST": "127.0.0.1",
        "GATEWAY_PORT": str(port), "FRONTEND_DIR": str(pages), "SITE_URL": f"http://127.0.0.1:{port}",
        "ALLOWED_ORIGINS": f"http://127.0.0.1:{port},http://localhost:{port}", "COOKIE_SECURE": "true",
        "MAIL_USER": mail, "MAIL_PASSWORD": settings.get("mail_password", ""), "MAIL_FROM": mail,
        "MAIL_BACKEND": "smtp" if mail and settings.get("mail_password") else "off",
        "CREWAI_STORAGE_DIR": str(folder / "crewai"), "PYTHONUNBUFFERED": "1",
    }
    job = kill_with_launcher()
    flags = 0x08000000 if sys.platform == "win32" else 0
    children = []
    for name in SERVICES:
        env = {**os.environ, **common, "SERVICE_NAME": name}
        output = open(logs / f"{name}.console.log", "ab")
        child = subprocess.Popen(service_command(name), env=env, stdout=output, stderr=subprocess.STDOUT,
                                 stdin=subprocess.DEVNULL, creationflags=flags, cwd=str(folder),
                                 preexec_fn=die_with_parent if sys.platform.startswith("linux") else None)
        if job:
            import ctypes
            handle = ctypes.windll.kernel32.OpenProcess(0x1F0FFF, False, child.pid)
            ctypes.windll.kernel32.AssignProcessToJobObject(job, handle)
        children.append(child)
    return children


def wait_until_up(url, children, seconds=120):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if any(child.poll() is not None for child in children):
            return False
        try:
            with urllib.request.urlopen(url + "/api/health", timeout=3) as response:
                health = json.loads(response.read())
                if response.status == 200 and all(health.get("games", {}).values()):
                    return True
        except (OSError, ValueError):
            pass
        time.sleep(0.5)
    return False


def stop(children):
    for child in children:
        if child.poll() is None:
            child.terminate()
    for child in children:
        try:
            child.wait(timeout=8)
        except subprocess.TimeoutExpired:
            child.kill()


def show_error(message):
    try:
        import tkinter as tk
        from tkinter import messagebox
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(APP, message)
        root.destroy()
    except Exception:
        print(message)


def show_window(url):
    try:
        import tkinter as tk
        root = tk.Tk()
    except Exception:
        return False
    root.title(APP)
    root.geometry("440x200")
    root.resizable(False, False)
    root.configure(padx=22, pady=18, bg="#0d0b1f")
    tk.Label(root, text="AI Arcade is running", font=("Segoe UI", 15, "bold"), fg="#ff3d81", bg="#0d0b1f").pack(anchor="w")
    tk.Label(root, text=f"The games are open in your browser at\n{url}", justify="left", fg="#f3f0ff",
             bg="#0d0b1f").pack(anchor="w", pady=(6, 14))
    buttons = tk.Frame(root, bg="#0d0b1f")
    buttons.pack(anchor="w")
    tk.Button(buttons, text="Open the arcade", command=lambda: webbrowser.open(url)).pack(side="left")
    tk.Button(buttons, text="Stop the arcade", command=root.destroy).pack(side="left", padx=10)
    tk.Label(root, text="Closing this window stops the games.", fg="#a9a2d6", bg="#0d0b1f").pack(anchor="w", pady=(14, 0))
    root.protocol("WM_DELETE_WINDOW", root.destroy)
    root.mainloop()
    return True


def keep_output():
    if sys.stdout is None or sys.stderr is None:
        log = open(data_dir() / "launcher.log", "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or log
        sys.stderr = sys.stderr or log


def stop_on_signal():
    def handler(signum, frame):
        raise KeyboardInterrupt
    for name in ("SIGTERM", "SIGHUP"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), handler)


def main():
    keep_output()
    stop_on_signal()
    port = free_port(PORT)
    settings = load_settings()
    if (not settings.get("llm_api_key") and not PRACTICE) or "--setup" in sys.argv:
        Setup(port).run()
        settings = load_settings()
    keys = load_secrets()
    children = start_services(settings, keys, port)
    url = f"http://127.0.0.1:{port}"
    try:
        if not wait_until_up(url, children):
            show_error("The arcade did not start. Close it and try again. Logs are in " + str(data_dir() / "logs"))
            return 1
        webbrowser.open(url)
        print(f"{APP} is running at {url}. Close this window to stop.")
        if not show_window(url):
            try:
                while all(child.poll() is None for child in children):
                    time.sleep(0.5)
            except KeyboardInterrupt:
                pass
    finally:
        stop(children)
    return 0


if __name__ == "__main__":
    sys.exit(main())
