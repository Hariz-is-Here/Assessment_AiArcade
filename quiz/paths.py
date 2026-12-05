import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for folder in (Path(__file__).resolve().parent, ROOT / "shared", ROOT / "harness"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
