import sys
from pathlib import Path

_quiz = Path(__file__).resolve().parents[1]
for _folder in (_quiz, _quiz.parent / "shared", _quiz.parent / "harness"):
    if str(_folder) not in sys.path:
        sys.path.insert(0, str(_folder))

from . import agent  # noqa: E402,F401
