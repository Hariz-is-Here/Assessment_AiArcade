import re
from functools import lru_cache
from pathlib import Path

FILES = Path(__file__).parent / "data" / "case_files"
TOP_K = 2
MIN_SCORE = 1.0
STOPWORDS = set("""a about after again all am an and any are as at be been before being but by can could did do does
for from had has have he her him his how i if in into is it its me my no not of on or our she should so some than that
the their them then there these they this those to up was we were what when where which who whom why will with would
you your tell know say said anything something files file case""".split())


def words(text):
    found = []
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        if word in STOPWORDS or len(word) < 2:
            continue
        for ending in ("ing", "es", "ed", "s"):
            if word.endswith(ending) and len(word) - len(ending) >= 3:
                word = word[: -len(ending)]
                break
        found.append(word)
    return found


@lru_cache
def passages():
    found = []
    for path in sorted(FILES.glob("*.md")):
        title = "case file"
        current, lines = None, []
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("# "):
                title = line[2:].strip()
            elif line.startswith("## "):
                if current:
                    found.append({"source": title, "heading": current, "text": " ".join(lines).strip()})
                current, lines = line[3:].strip(), []
            elif line.strip():
                lines.append(line.strip())
        if current:
            found.append({"source": title, "heading": current, "text": " ".join(lines).strip()})
    for item in found:
        item["words"] = set(words(item["heading"] + " " + item["text"]))
        item["heading_words"] = set(words(item["heading"]))
    return tuple(found)


def search(question, top_k=TOP_K):
    asked = set(words(question))
    if not asked:
        return []
    scored = []
    for item in passages():
        score = len(asked & item["words"]) + 0.5 * len(asked & item["heading_words"])
        if score >= MIN_SCORE:
            scored.append((score, item))
    scored.sort(key=lambda pair: -pair[0])
    return [{"source": item["source"], "heading": item["heading"], "text": item["text"]} for _, item in scored[:top_k]]
