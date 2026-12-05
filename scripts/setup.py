import secrets
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVICES = ["gateway", "mystery", "kitchen", "quiz"]
GENERATED = {"JWT_SECRET": 48, "INTERNAL_SECRET": 48, "PROXY_SECRET": 32}
COMMON = {"LLM_PROVIDER": "fake", "SITE_URL": "http://localhost:3100", "COOKIE_SECURE": "true",
          "GATEWAY_URL": "http://127.0.0.1:8300"}


def developer_defaults(password):
    if shutil.which("docker"):
        return {**COMMON, "DEV_DB_PASSWORD": password, "DEV_DB_PORT": "5432", "DEV_REDIS_PORT": "6379",
                "DATABASE_URL": f"postgresql+psycopg://arcade:{password}@127.0.0.1:5432/arcade",
                "MYSTERY_DB_URL": f"postgresql://arcade:{password}@127.0.0.1:5432/arcade",
                "REDIS_URL": "redis://127.0.0.1:6379/0",
                "MAIL_HOST": "127.0.0.1", "MAIL_PORT": "1025", "MAIL_SECURITY": "none", "MAIL_FROM": "arcade@localhost"}
    print("Docker was not found: using SQLite files and in-memory rate limits instead of PostgreSQL and Redis.")
    return {**COMMON, "MAIL_BACKEND": "off"}


def run(command, cwd=ROOT):
    print("+", " ".join(str(c) for c in command), flush=True)
    subprocess.run([str(c) for c in command], cwd=cwd, check=True, shell=sys.platform == "win32" and command[0] == "npm")


def venv_python(service):
    folder = ROOT / service / ".venv"
    return folder / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")


def make_env():
    target = ROOT / ".env"
    if target.exists():
        print(".env already exists, leaving it alone.")
        return
    defaults = developer_defaults(secrets.token_urlsafe(24).replace("-", "x").replace("_", "y"))
    lines, seen = [], set()
    for line in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines():
        name = line.split("=", 1)[0].strip()
        if line.startswith("#") or "=" not in line:
            lines.append(line)
        elif name in GENERATED:
            lines.append(f"{name}={secrets.token_urlsafe(GENERATED[name])}")
        elif name in defaults:
            lines.append(f"{name}={defaults[name]}")
        else:
            lines.append(line)
        seen.add(name)
    lines += [f"{name}={value}" for name, value in defaults.items() if name not in seen]
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("Created .env with new random secrets. Put your model key in LLM_API_KEY when you want the real model.")


def main():
    if sys.version_info < (3, 11):
        sys.exit("Python 3.11 or newer is needed.")
    for service in SERVICES:
        if not venv_python(service).exists():
            run([sys.executable, "-m", "venv", ROOT / service / ".venv"])
        run([venv_python(service), "-m", "pip", "install", "--upgrade", "pip"])
        run([venv_python(service), "-m", "pip", "install", "-r", ROOT / service / "requirements.txt"])
    if shutil.which("npm"):
        run(["npm", "ci"], cwd=ROOT / "frontend")
    else:
        print("npm was not found. Install Node.js (current LTS) and run: cd frontend && npm ci")
    make_env()
    print("\nSetup done. Next: python scripts/start.py   (then open http://localhost:3100)")


if __name__ == "__main__":
    main()
