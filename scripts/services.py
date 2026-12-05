import os
import signal
import subprocess
import sys
import time
import urllib.request
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PORTS = {"gateway": 8300, "mystery": 8301, "kitchen": 8302, "quiz": 8303}
PORT_SETTINGS = {"gateway": "GATEWAY_PORT", "mystery": "MYSTERY_PORT", "kitchen": "KITCHEN_PORT", "quiz": "QUIZ_PORT"}


def python_for(service):
    folder = ROOT / service / ".venv"
    for candidate in (folder / "Scripts" / "python.exe", folder / "bin" / "python"):
        if candidate.exists():
            return str(candidate)
    return sys.executable


def healthy(port, timeout=1.0):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/" + ("api/health" if port == PORTS["gateway"] else "health"),
                                    timeout=timeout) as response:
            return response.status == 200
    except OSError:
        return False


@contextmanager
def running(names=None, env=None, ports=None, quiet=True, wait_seconds=90):
    names = names or list(PORTS)
    ports = {**PORTS, **(ports or {})}
    processes = []
    log_folder = ROOT / "logs"
    log_folder.mkdir(exist_ok=True)
    try:
        for name in names:
            child_env = {**os.environ, **(env or {}), "SERVICE_NAME": name, PORT_SETTINGS[name]: str(ports[name]),
                         "PYTHONUNBUFFERED": "1",
                         "MYSTERY_URL": f"http://127.0.0.1:{ports['mystery']}",
                         "KITCHEN_URL": f"http://127.0.0.1:{ports['kitchen']}",
                         "QUIZ_URL": f"http://127.0.0.1:{ports['quiz']}"}
            output = open(log_folder / f"{name}.console.log", "ab") if quiet else None
            processes.append((name, subprocess.Popen([python_for(name), "main.py"], cwd=ROOT / name, env=child_env,
                                                     stdout=output, stderr=subprocess.STDOUT if quiet else None)))
        deadline = time.time() + wait_seconds
        for name, process in processes:
            while not healthy(ports[name]):
                if process.poll() is not None:
                    raise RuntimeError(f"{name} stopped while starting. See logs/{name}.console.log")
                if time.time() > deadline:
                    raise RuntimeError(f"{name} did not start in {wait_seconds} seconds. See logs/{name}.console.log")
                time.sleep(0.3)
        yield {name: f"http://127.0.0.1:{ports[name]}" for name in names}
    finally:
        for _, process in processes:
            if process.poll() is None:
                process.terminate()
        for _, process in processes:
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()


def stop_on_terminate():
    def handler(signum, frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, handler)


def main():
    stop_on_terminate()
    names = [name for name in sys.argv[1:] if name in PORTS] or list(PORTS)
    with running(names, quiet=False) as urls:
        for name, url in urls.items():
            print(f"{name:8} {url}")
        print("All running. Press Ctrl+C to stop.")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("Stopping...")


if __name__ == "__main__":
    main()
