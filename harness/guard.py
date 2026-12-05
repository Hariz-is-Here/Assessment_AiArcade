import json
import re
import unicodedata

from pydantic import BaseModel, ValidationError

MAX_INPUT = 200
MIN_INPUT = 2
CONTROL_CHARACTERS = re.compile(r"[\x00-\x08\x0b-\x1f\x7f​-‏‪-‮⁦-⁩]")
MAX_STEPS = 12
MAX_TOKENS_PER_GAME = 20000
MODEL_TIMEOUT_SECONDS = 30
SAFE_FALLBACKS = {"mystery": "unclear", "kitchen": None, "quiz": None}


class BadInput(ValueError):
    pass


def clean_input(text, limit=MAX_INPUT, minimum=MIN_INPUT):
    if not isinstance(text, str):
        raise BadInput("Type some words.")
    text = unicodedata.normalize("NFKC", text)
    text = CONTROL_CHARACTERS.sub(" ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > limit:
        raise BadInput(f"Keep it under {limit} characters.")
    if len(text) < minimum:
        raise BadInput("That is too short. Type a little more.")
    return text


def parse(reply, shape: type[BaseModel]):
    if isinstance(reply, shape):
        return reply
    if isinstance(reply, dict):
        return shape.model_validate(reply)
    found = re.search(r"\{.*\}", str(reply or ""), re.DOTALL)
    if not found:
        raise ValueError(f"No JSON object for {shape.__name__}")
    return shape.model_validate(json.loads(found.group(0)))


def validate(reply, shape, game):
    try:
        return parse(reply, shape)
    except (ValueError, ValidationError, json.JSONDecodeError):
        return SAFE_FALLBACKS.get(game)


def clean_reply(text, limit=700):
    text = CONTROL_CHARACTERS.sub(" ", str(text or ""))
    text = re.sub(r"<[^>]{0,40}>", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return SAFE_FALLBACKS["mystery"]
    return text[:limit].rstrip() + ("..." if len(text) > limit else "")


def within_budget(steps, tokens, max_steps=MAX_STEPS, max_tokens=MAX_TOKENS_PER_GAME):
    return steps < max_steps and tokens < max_tokens


def never_in(prompt, secrets):
    text = prompt if isinstance(prompt, str) else json.dumps(prompt, default=str)
    lowered = text.lower()
    for secret in secrets:
        if secret and str(secret).lower() in lowered:
            raise AssertionError(f"A secret reached a prompt: {str(secret)[:4]}...")
    return True
