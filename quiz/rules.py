import random
import re

ROUNDS = 5
ANSWER_SECONDS = 30
GRACE_SECONDS = 2
POINTS = 10
FAST_BONUS = 5
FAST_SECONDS = 5
QUESTION_TRIES = 3
PANEL_TIMEOUT_SECONDS = 45
TOPIC_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9 &'\-]{1,39}")
TOPICS = ["Science", "Malaysia", "Geography", "Technology", "Food"]
PLAYERS = ["you", "rookie", "professor", "joker"]


class BadMove(ValueError):
    pass


def clean_topic(topic):
    topic = re.sub(r"\s+", " ", str(topic or "")).strip()
    if not TOPIC_PATTERN.fullmatch(topic):
        raise BadMove("Pick a topic from the list.")
    for allowed in TOPICS:
        if allowed.lower() == topic.lower():
            return allowed
    raise BadMove("Pick a topic from the list: " + ", ".join(TOPICS) + ".")


def shuffled(question, rng=random):
    order = list(range(4))
    rng.shuffle(order)
    options = [question.options[i] for i in order]
    return options, order.index(question.correct)


def in_time(asked_at, now):
    return 0 <= now - asked_at <= ANSWER_SECONDS + GRACE_SECONDS


def score(scores, correct, choices, fast=()):
    updated = dict(scores)
    for player, choice in choices.items():
        if choice is not None and choice == correct:
            updated[player] = updated.get(player, 0) + POINTS + (FAST_BONUS if player in fast else 0)
    return updated


def clean_choice(choice):
    if isinstance(choice, bool) or not isinstance(choice, int) or not 0 <= choice <= 3:
        raise BadMove("Pick one of the four answers.")
    return choice
