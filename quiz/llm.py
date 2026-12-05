import asyncio
import time
from typing import AsyncGenerator

from google.adk.models import BaseLlm, LlmResponse
from google.genai import types

import fake_model
import logs
import trace
from arcade import REQUEST_ID, is_fake, llm_settings, model_timeout

GAME = "quiz"
SEEN = []


def request_text(llm_request):
    system = str(llm_request.config.system_instruction or "") if llm_request.config else ""
    parts = []
    for content in llm_request.contents or []:
        for part in content.parts or []:
            if part.text:
                parts.append(part.text)
    return system, "\n".join(parts)


class ArcadeModel(BaseLlm):
    step: str = "agent"
    inner: object | None = None

    async def generate_content_async(self, llm_request, stream: bool = False) -> AsyncGenerator[LlmResponse, None]:
        system, user = request_text(llm_request)
        SEEN.append({"step": self.step, "system": system, "user": user})
        del SEEN[:-200]
        started = time.time()
        if self.inner is None:
            try:
                text = fake_model.complete(GAME, self.step, system, user)
            except Exception as error:
                logs.record_model_call(GAME, self.step, REQUEST_ID.get(), started, 0, 0, "fake", "error",
                                       error=type(error).__name__)
                raise
            input_tokens, output_tokens = fake_model.tokens(system + user), fake_model.tokens(text)
            logs.record_model_call(GAME, self.step, REQUEST_ID.get(), started, input_tokens, output_tokens, "fake")
            trace.trace(GAME, self.step, system, user, text)
            yield LlmResponse(content=types.Content(role="model", parts=[types.Part(text=text)]),
                              usage_metadata=types.GenerateContentResponseUsageMetadata(
                                  prompt_token_count=input_tokens, candidates_token_count=output_tokens,
                                  total_token_count=input_tokens + output_tokens))
            return
        last = None
        try:
            async with asyncio.timeout(model_timeout()):
                async for response in self.inner.generate_content_async(llm_request, stream=False):
                    last = response
        except TimeoutError:
            logs.record_model_call(GAME, self.step, REQUEST_ID.get(), started, 0, 0, self.model, "timeout")
            raise
        except Exception as error:
            logs.record_model_call(GAME, self.step, REQUEST_ID.get(), started, 0, 0, self.model, "error",
                                   error=type(error).__name__)
            raise
        usage = last.usage_metadata if last else None
        input_tokens = (usage.prompt_token_count or 0) if usage else 0
        output_tokens = (usage.candidates_token_count or 0) if usage else 0
        logs.record_model_call(GAME, self.step, REQUEST_ID.get(), started, input_tokens, output_tokens, self.model)
        text = "".join(p.text or "" for p in (last.content.parts if last and last.content else []))
        trace.trace(GAME, self.step, system, user, text)
        if last:
            yield last


def get_model(step):
    if is_fake():
        return ArcadeModel(model=f"fake-{step}", step=step)
    from google.adk.models.lite_llm import LiteLlm
    options = llm_settings()
    extra = {"api_base": options["LLM_BASE_URL"]} if options["LLM_BASE_URL"] else {}
    if options["LLM_REASONING_EFFORT"]:
        extra["reasoning_effort"] = options["LLM_REASONING_EFFORT"]
    inner = LiteLlm(model=f"openai/{options['LLM_MODEL']}", api_key=options["LLM_API_KEY"], drop_params=True, **extra)
    return ArcadeModel(model=options["LLM_MODEL"], step=step, inner=inner)
