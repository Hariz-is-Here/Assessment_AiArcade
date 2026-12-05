import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from services import ROOT, running, stop_on_terminate  # noqa: E402


def env_value(name):
    path = ROOT / ".env"
    for line in path.read_text(encoding="utf-8").splitlines() if path.exists() else []:
        if line.startswith(name + "="):
            return line.split("=", 1)[1].strip()
    return ""


def docker_services(action="up"):
    if "@127.0.0.1:" not in env_value("DATABASE_URL") or not env_value("DEV_DB_PASSWORD"):
        return
    if not shutil.which("docker"):
        sys.exit("DATABASE_URL points at PostgreSQL in Docker, but Docker was not found. Start Docker Desktop.")
    base = ["docker", "compose", "--env-file", str(ROOT / ".env"), "-f", str(ROOT / "docker" / "dev-services.yml")]
    command = base + (["up", "-d", "--wait"] if action == "up" else ["stop"])
    print("+", " ".join(command[2:]), flush=True)
    if subprocess.run(command).returncode:
        sys.exit("Docker could not start PostgreSQL, Redis and Mailpit.\n"
                 "- Is Docker Desktop running?\n"
                 "- 'ports are not available' means another program uses that port (often a PostgreSQL you installed).\n"
                 "  Set DEV_DB_PORT (or DEV_REDIS_PORT) in .env to a free port, change the same port in DATABASE_URL and\n"
                 "  MYSTERY_DB_URL (or REDIS_URL), then run this again. Windows: see reserved ports with\n"
                 "  netsh interface ipv4 show excludedportrange protocol=tcp")


def main():
    if "--stop-docker" in sys.argv:
        docker_services("stop")
        return
    if not (ROOT / ".env").exists():
        sys.exit("No .env yet. Run: python scripts/setup.py")
    docker_services("up")
    stop_on_terminate()
    env = {"ARCADE_ENV_FILE": str(ROOT / ".env")}
    with running(env=env, quiet=False) as urls:
        print("Services:", ", ".join(f"{k} {v}" for k, v in urls.items()))
        web = subprocess.Popen(["npm", "run", "dev"], cwd=ROOT / "frontend", shell=sys.platform == "win32",
                               env={**os.environ, "NUXT_GATEWAY_URL": urls["gateway"],
                                    "NUXT_PROXY_SECRET": env_value("PROXY_SECRET")})
        print("Open http://localhost:3100   (Mailpit inbox: http://localhost:8025)   Ctrl+C stops everything.")
        for _ in range(60):
            try:
                urllib.request.urlopen("http://127.0.0.1:3100/api/health", timeout=2)
                break
            except OSError:
                time.sleep(1)
        try:
            while web.poll() is None:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
        finally:
            web.terminate()


if __name__ == "__main__":
    main()
