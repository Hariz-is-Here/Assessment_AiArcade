import time
from functools import lru_cache

import fake_model
import logs
import trace
from arcade import REQUEST_ID, is_fake, llm_settings, model_timeout

GAME = "mystery"
MAX_REPLY_TOKENS = 220


class ModelUnavailable(RuntimeError):
    pass


@lru_cache
def chat_model():
    from langchain_openai import ChatOpenAI
    options = llm_settings()
    return ChatOpenAI(model=options["LLM_MODEL"], api_key=options["LLM_API_KEY"],
                      base_url=options["LLM_BASE_URL"] or None, timeout=model_timeout(), max_retries=0,
                      stream_usage=True, max_completion_tokens=MAX_REPLY_TOKENS,
                      reasoning_effort=options["LLM_REASONING_EFFORT"] or None)


def fake_call(step, system, user, on_token):
    text = fake_model.complete(GAME, step, system, user)
    if on_token:
        for word in text.split(" "):
            on_token(word + " ")
    return {"text": text, "input_tokens": fake_model.tokens(system + user), "output_tokens": fake_model.tokens(text),
            "model": "fake"}


def real_call(step, system, user, on_token):
    from langchain_core.messages import HumanMessage, SystemMessage
    messages = [SystemMessage(system), HumanMessage(user)]
    model = chat_model()
    if on_token:
        parts, usage = [], {}
        for chunk in model.stream(messages):
            if chunk.text:
                parts.append(chunk.text)
                on_token(chunk.text)
            if chunk.usage_metadata:
                usage = chunk.usage_metadata
        text = "".join(parts)
    else:
        reply = model.invoke(messages)
        text, usage = reply.text, reply.usage_metadata or {}
    return {"text": text, "input_tokens": usage.get("input_tokens", 0), "output_tokens": usage.get("output_tokens", 0),
            "model": model.model_name}


def ask(step, system, user, on_token=None, tries=2):
    sent = []

    def counted(token):
        sent.append(token)
        on_token(token)

    call = fake_call if is_fake() else real_call
    for attempt in range(tries):
        try:
            result = logs.timed_model_call(GAME, step, REQUEST_ID.get(),
                                           lambda: call(step, system, user, counted if on_token else None), attempt)
            trace.trace(GAME, step, system, user, result["text"], tokens=[result["input_tokens"], result["output_tokens"]])
            return result
        except Exception as error:
            if sent or attempt == tries - 1:
                raise ModelUnavailable(str(type(error).__name__)) from error
            time.sleep(0.5)
