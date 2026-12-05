import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from services import ROOT, python_for  # noqa: E402


def main():
    failed = []
    for service in ("gateway", "mystery", "kitchen", "quiz"):
        print(f"\n=== {service} tests ===", flush=True)
        if subprocess.run([python_for(service), "-m", "pytest", "-q", "-p", "no:logging", "tests"],
                          cwd=ROOT / service).returncode:
            failed.append(service)
    print("\n=== evaluation harness (practice model) ===", flush=True)
    if subprocess.run([sys.executable, "evals/run.py", "--model", "fake"], cwd=ROOT).returncode:
        failed.append("evals")
    print("\nAll passed." if not failed else f"\nFailed: {', '.join(failed)}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
