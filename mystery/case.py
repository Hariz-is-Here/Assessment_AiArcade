import json
from pathlib import Path

DATA = Path(__file__).parent / "data"
MAX_QUESTIONS = 12
MAX_QUESTION_LENGTH = 200
MAX_TOKENS_PER_GAME = 20000

PUBLIC = json.loads((DATA / "case.json").read_text(encoding="utf-8"))
SUSPECTS = {s["id"]: s for s in PUBLIC["suspects"]}
ROOMS = {r["id"]: r for r in PUBLIC["rooms"]}
WEAPONS = {w["id"]: w for w in PUBLIC["weapons"]}
CLUE_ROOM = {clue["id"]: room["id"] for room in PUBLIC["rooms"] for clue in room["clues"]}


def clue_texts(clue_ids):
    texts = []
    for clue_id in clue_ids:
        room = ROOMS.get(CLUE_ROOM.get(clue_id, ""))
        if room:
            texts.extend(clue["text"] for clue in room["clues"] if clue["id"] == clue_id)
    return texts


def clues_in(room_id):
    return [clue["id"] for clue in ROOMS[room_id]["clues"]]


def page_view():
    return {
        "title": PUBLIC["title"], "intro": PUBLIC["intro"], "victim": PUBLIC["victim"],
        "suspects": [{key: s[key] for key in ("id", "name", "role", "alibi")} for s in PUBLIC["suspects"]],
        "rooms": [{key: r[key] for key in ("id", "name", "description")} for r in PUBLIC["rooms"]],
        "weapons": PUBLIC["weapons"], "max_questions": MAX_QUESTIONS, "max_question_length": MAX_QUESTION_LENGTH,
    }


def judge(suspect_id, weapon_id):
    solution = json.loads((DATA / "solution.json").read_text(encoding="utf-8"))
    return suspect_id == solution["killer"] and weapon_id == solution["weapon"]
