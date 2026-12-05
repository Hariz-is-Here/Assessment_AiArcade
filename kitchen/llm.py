import os

os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
os.environ.setdefault("OTEL_SDK_DISABLED", "true")
os.environ.setdefault("CREWAI_TRACING_ENABLED", "false")
os.environ.setdefault("CREWAI_DISABLE_VERSION_CHECK", "true")

import json  # noqa: E402
import time  # noqa: E402

from arcade import REQUEST_ID, is_fake, llm_settings, model_timeout  # noqa: E402, I001

from crewai import LLM, BaseLLM  # noqa: E402

import fake_model  # noqa: E402
import logs  # noqa: E402
import trace  # noqa: E402

GAME = "kitchen"
MAX_REPLY_TOKENS = 700


def as_text(messages):
    if isinstance(messages, str):
        return "", messages
    system = "\n".join(str(m.get("content", "")) for m in messages if m.get("role") == "system")
    user = "\n".join(str(m.get("content", "")) for m in messages if m.get("role") != "system")
    return system, user


class ArcadeLLM(BaseLLM):
    step: str = "agent"
    inner: object | None = None

    def call(self, messages, tools=None, callbacks=None, available_functions=None, from_task=None, from_agent=None,
             response_model=None, **kwargs):
        system, user = as_text(messages)

        def fake():
            text = fake_model.complete(GAME, self.step, system, user)
            return {"text": text, "input_tokens": fake_model.tokens(system + user),
                    "output_tokens": fake_model.tokens(text), "model": "fake"}

        def real():
            before = self.inner.get_token_usage_summary()
            started = time.time()
            text = self.inner.call(messages)
            after = self.inner.get_token_usage_summary()
            if time.time() - started > model_timeout() * 2:
                raise TimeoutError("model too slow")
            return {"text": str(text), "input_tokens": after.prompt_tokens - before.prompt_tokens,
                    "output_tokens": after.completion_tokens - before.completion_tokens, "model": self.model}

        result = logs.timed_model_call(GAME, self.step, REQUEST_ID.get(), fake if is_fake() else real)
        trace.trace(GAME, self.step, system, user, result["text"])
        return result["text"]

    def supports_function_calling(self):
        return False

    def supports_stop_words(self):
        return False

    def get_context_window_size(self):
        return 32000


def get_llm(step):
    if is_fake():
        return ArcadeLLM(model="fake", step=step)
    options = llm_settings()
    inner = LLM(model=f"openai/{options['LLM_MODEL']}", api_key=options["LLM_API_KEY"],
                base_url=options["LLM_BASE_URL"] or None, timeout=model_timeout(),
                max_completion_tokens=MAX_REPLY_TOKENS, max_retries=1,
                reasoning_effort=options["LLM_REASONING_EFFORT"] or None)
    return ArcadeLLM(model=options["LLM_MODEL"], step=step, inner=inner)


def schema_line(shape):
    return "Reply with only a JSON object with these fields: " + json.dumps(
        {name: str(field.annotation) for name, field in shape.model_fields.items()})
