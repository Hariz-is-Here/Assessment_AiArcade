import argparse
import os
import re
import shutil
import stat
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
BUILD = ROOT / "build"
APP = DIST / "AIArcade"
SERVICES = ["gateway", "mystery", "kitchen", "quiz"]
APPIMAGETOOL = "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage"
PYINSTALLER = "pyinstaller==6.22.3"
KEY_PATTERN = re.compile(rb"(?<![A-Za-z0-9-])sk-(proj-)?[A-Za-z0-9_-]{32,}")


def run(command, cwd=ROOT, env=None):
    print("+", " ".join(str(c) for c in command), flush=True)
    subprocess.run([str(c) for c in command], cwd=cwd, check=True, env=env,
                   shell=sys.platform == "win32" and str(command[0]) == "npm")


def venv_python(folder):
    return folder / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")


def build_pages():
    run(["npm", "ci"], cwd=ROOT / "frontend")
    run(["npm", "run", "generate"], cwd=ROOT / "frontend")
    public = ROOT / "frontend" / ".output" / "public"
    if not (public / "index.html").is_file():
        raise SystemExit("Nuxt generate did not produce index.html")
    shutil.copytree(public, APP / "pages", dirs_exist_ok=True)


def build_service(name):
    venv = BUILD / "venvs" / name
    if not venv_python(venv).exists():
        run([sys.executable, "-m", "venv", venv])
    python = venv_python(venv)
    run([python, "-m", "pip", "install", "--quiet", "--upgrade", "pip"])
    run([python, "-m", "pip", "install", "--quiet", "-r", ROOT / name / "requirements.txt", PYINSTALLER])
    run([python, "-m", "PyInstaller", "--noconfirm", "--clean", "--log-level", "WARN",
         "--distpath", APP / "services", "--workpath", BUILD / "pyinstaller" / name, ROOT / "installer" / "service.spec"],
        env={**os.environ, "SERVICE": name})


def build_launcher():
    venv = BUILD / "venvs" / "launcher"
    if not venv_python(venv).exists():
        run([sys.executable, "-m", "venv", venv])
    python = venv_python(venv)
    run([python, "-m", "pip", "install", "--quiet", PYINSTALLER])
    run([python, "-m", "PyInstaller", "--noconfirm", "--clean", "--log-level", "WARN", "--distpath", BUILD / "launcher",
         "--workpath", BUILD / "pyinstaller" / "launcher", ROOT / "installer" / "launcher.spec"])
    shutil.copytree(BUILD / "launcher" / "launcher", APP, dirs_exist_ok=True)


def check_clean():
    bad = [p for p in APP.rglob("*") if p.name in (".env", "settings.json", "secrets.json") or p.suffix in (".db", ".sqlite3")
           or (p.name.startswith(".env.") and p.name != ".env.example")]
    if bad:
        raise SystemExit(f"Refusing to package private files: {bad[:5]}")
    for path in APP.rglob("*"):
        if path.is_file() and path.stat().st_size < 20_000_000 and KEY_PATTERN.search(path.read_bytes()):
            raise SystemExit(f"Something that looks like an API key is inside {path}")
    print("Checked: no key, .env, settings or database in the bundle.")


def build_windows(version):
    candidates = [shutil.which("iscc"), Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Inno Setup 6" / "ISCC.exe"]
    iscc = next((Path(c) for c in candidates if c and Path(c).is_file()), None)
    if not iscc:
        raise SystemExit("Inno Setup 6 was not found. Install it from https://jrsoftware.org/isdl.php")
    run([iscc, f"/DMyAppVersion={version}", ROOT / "installer" / "windows.iss"])


def build_appimage(version):
    appdir = BUILD / "AppDir"
    shutil.rmtree(appdir, ignore_errors=True)
    (appdir / "usr" / "lib").mkdir(parents=True)
    shutil.copytree(APP, appdir / "usr" / "lib" / "ai-arcade")
    shutil.copy(ROOT / "installer" / "linux" / "AppRun", appdir / "AppRun")
    (appdir / "AppRun").chmod(0o755)
    shutil.copy(ROOT / "installer" / "linux" / "ai-arcade.desktop", appdir / "ai-arcade.desktop")
    shutil.copy(ROOT / "installer" / "icon.png", appdir / "ai-arcade.png")
    tool = BUILD / "appimagetool"
    if not tool.is_file():
        urllib.request.urlretrieve(APPIMAGETOOL, tool)
        tool.chmod(tool.stat().st_mode | stat.S_IEXEC)
    run([tool, "--appimage-extract-and-run", appdir, DIST / f"AIArcade-{version}.AppImage"], env={**os.environ, "ARCH": "x86_64"})


def build_deb(version):
    root = BUILD / "deb"
    shutil.rmtree(root, ignore_errors=True)
    shutil.copytree(APP, root / "opt" / "ai-arcade")
    (root / "usr" / "bin").mkdir(parents=True)
    os.symlink("/opt/ai-arcade/AIArcade", root / "usr" / "bin" / "ai-arcade")
    apps = root / "usr" / "share" / "applications"
    apps.mkdir(parents=True)
    (apps / "ai-arcade.desktop").write_text((ROOT / "installer" / "linux" / "ai-arcade.desktop").read_text()
                                            .replace("Exec=AIArcade", "Exec=/opt/ai-arcade/AIArcade"))
    icons = root / "usr" / "share" / "icons" / "hicolor" / "256x256" / "apps"
    icons.mkdir(parents=True)
    shutil.copy(ROOT / "installer" / "icon.png", icons / "ai-arcade.png")
    (root / "DEBIAN").mkdir()
    (root / "DEBIAN" / "control").write_text(
        f"Package: ai-arcade\nVersion: {version}\nSection: games\nPriority: optional\nArchitecture: amd64\n"
        "Depends: libx11-6\nMaintainer: Muhammad Hariz <Hariz-is-Here@users.noreply.github.com>\n"
        "Description: AI Arcade\n Three AI games behind one sign-in. Uses the player's own model API key.\n")
    run(["dpkg-deb", "--build", "--root-owner-group", root, DIST / f"AIArcade-{version}.deb"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", default="1.0.0")
    parser.add_argument("--only", nargs="*", default=SERVICES, help="services to bundle (default: all four)")
    parser.add_argument("--skip-pages", action="store_true")
    parser.add_argument("--bundle-only", action="store_true", help="stop after dist/AIArcade (no installer)")
    options = parser.parse_args()
    version = options.version if re.fullmatch(r"\d+\.\d+\.\d+([.-][\w.]+)?", options.version) else "0.0.0-dev"
    APP.mkdir(parents=True, exist_ok=True)
    if not options.skip_pages:
        build_pages()
    for name in options.only:
        build_service(name)
    build_launcher()
    check_clean()
    if options.bundle_only:
        print("Bundle ready in", APP)
        return
    if sys.platform == "win32":
        build_windows(version)
    elif sys.platform.startswith("linux"):
        build_appimage(version)
        build_deb(version)
    print("Done. Look in", DIST)


if __name__ == "__main__":
    main()
