import json

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

import guard
import logs
import rules
from models import Answer, HostLine, Question
from quiz_agents.agent import panel, question_writer

APP = "quiz"


class WriterFailed(RuntimeError):
    pass


def message(text):
    return types.Content(role="user", parts=[types.Part(text=text)])


class QuizAI:
    def __init__(self, leak=False):
        self.leak = leak
        self.sessions = InMemorySessionService()
        self.writer = Runner(app_name=APP, agent=question_writer(), session_service=self.sessions)
        workflow = panel("default" if leak else "none", leak=leak)
        self.panel = Runner(app_name=APP, agent=workflow, session_service=self.sessions)

    async def run(self, runner, session_id, user_id, text):
        output = None
        async for event in runner.run_async(user_id=user_id, session_id=session_id, new_message=message(text)):
            if getattr(event, "output", None) is not None:
                output = event.output
        return output

    async def write(self, topic, avoid, game_id, number):
        for attempt in range(rules.QUESTION_TRIES):
            session = await self.sessions.create_session(app_name=APP, user_id="writer")
            text = (f"<topic>{topic}</topic>\n<avoid>{' | '.join(avoid)}</avoid>\n<game>{game_id}</game>\n"
                    f"<round>{number}.{attempt}</round>")
            try:
                output = await self.run(self.writer, session.id, "writer", text)
                if output is None:
                    stored = await self.sessions.get_session(app_name=APP, user_id="writer", session_id=session.id)
                    output = stored.state.get("question_writer")
                question = guard.parse(output if isinstance(output, dict) else json.dumps(output), Question)
            except Exception as error:
                logs.log_event("WARNING", "question_rejected", game="quiz", attempt=attempt, error=type(error).__name__)
                await self.sessions.delete_session(app_name=APP, user_id="writer", session_id=session.id)
                continue
            if len({o.strip().lower() for o in question.options}) < 4:
                logs.log_event("WARNING", "question_rejected", game="quiz", attempt=attempt, error="duplicate options")
                continue
            if not self.leak:
                await self.sessions.delete_session(app_name=APP, user_id="writer", session_id=session.id)
            return question, session.id
        raise WriterFailed("The question writer did not produce a valid question.")

    async def ask_panel(self, stripped, writer_session=None):
        if self.leak and writer_session:
            session_id, user_id = writer_session, "writer"
        else:
            session_id = (await self.sessions.create_session(app_name=APP, user_id="panel")).id
            user_id = "panel"
        try:
            output = await self.run(self.panel, session_id, user_id, json.dumps(stripped))
        except Exception as error:
            logs.log_event("WARNING", "panel_failed", game="quiz", error=type(error).__name__)
            output = {}
        finally:
            if user_id == "panel":
                await self.sessions.delete_session(app_name=APP, user_id="panel", session_id=session_id)
        picks = {}
        for name in ("fact_checker", *rules.PLAYERS[1:]):
            answer = guard.validate((output or {}).get(name), Answer, "quiz")
            picks[name] = answer.model_dump() if answer else None
        host = guard.validate((output or {}).get("host"), HostLine, "quiz")
        picks["host"] = host.line if host else "And the answer is..."
        return picks
