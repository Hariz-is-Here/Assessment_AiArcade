import asyncio
import contextvars
import time
import uuid

import logs
import recorder
import rules
from ai import WriterFailed
from arcade import flag
from service import GameError


class Game:
    def __init__(self, topic, players, ai=None, owner="", game_id=None, clock=time.time):
        self.id = game_id or uuid.uuid4().hex
        self.owner = owner
        self.topic = rules.clean_topic(topic)
        self.players = list(players)
        self.scores = {player: 0 for player in self.players}
        self.ai = ai
        self.clock = clock
        self.number = 0
        self.rounds = []
        self.current = None
        self.status = "ready"
        self.created = clock()
        self.lock = asyncio.Lock()

    async def next_round(self):
        async with self.lock:
            if self.current and not rules.in_time(self.current["asked_at"], self.clock()):
                await self._finish(late=True)
            if self.status == "finished":
                raise GameError(409, "This game is over. Start a new one.")
            if self.current:
                return self.view()
            asked = [r["question"] for r in self.rounds]
            try:
                question, writer_session = await self.ai.write(self.topic, asked, self.id, self.number + 1)
            except WriterFailed:
                logs.log_event("WARNING", "round_skipped", game="quiz", game_id=self.id, round=self.number + 1)
                raise GameError(503, "The question writer is stuck (the AI did not answer). Your score is safe. Try the round again.")
            options, correct = rules.shuffled(question)
            self.number += 1
            stripped = {"question": question.question, "options": options}
            self.current = {"number": self.number, "question": question.question, "options": options,
                            "correct": correct, "explanation": question.explanation, "asked_at": self.clock(),
                            "answers": {}, "late": False, "stripped": stripped, "writer_session": writer_session}
            if flag("QUIZ_PANEL_EARLY", True):
                context = contextvars.copy_context()
                usage = {"input_tokens": 0, "output_tokens": 0, "calls": 0}
                context.run(recorder.USAGE.set, usage)
                self.current["usage"] = usage
                self.current["panel"] = asyncio.create_task(self.ai.ask_panel(stripped, writer_session), context=context)
            self.status = "question"
            logs.log_event("INFO", "round_started", game="quiz", game_id=self.id, round=self.number)
            return self.view()

    async def answer(self, player, choice):
        choice = rules.clean_choice(choice)
        async with self.lock:
            if not self.current:
                raise GameError(409, "There is no question waiting. Ask for the next round.")
            if player in self.current["answers"] or self.current.get("late_answer"):
                raise GameError(409, "You already answered this question.")
            now = self.clock()
            if rules.in_time(self.current["asked_at"], now):
                self.current["answers"][player] = {"choice": choice, "seconds": round(now - self.current["asked_at"], 2)}
            else:
                self.current["late_answer"] = True
                logs.log_event("WARNING", "answer_late", game="quiz", game_id=self.id, round=self.number)
            return await self._finish(late=not rules.in_time(self.current["asked_at"], now))

    async def finish_round(self):
        async with self.lock:
            if not self.current:
                raise GameError(409, "There is no question waiting.")
            return await self._finish(late=not rules.in_time(self.current["asked_at"], self.clock()))

    async def _finish(self, late=False):
        current = self.current
        task = current.get("panel")
        try:
            if task is None:
                task = asyncio.create_task(self.ai.ask_panel(current["stripped"], current["writer_session"]))
            picks = await asyncio.wait_for(task, rules.PANEL_TIMEOUT_SECONDS)
        except (asyncio.TimeoutError, Exception) as error:
            logs.log_event("WARNING", "panel_failed", game="quiz", game_id=self.id, error=type(error).__name__)
            picks = {name: None for name in ("fact_checker", *rules.PLAYERS[1:])}
            picks["host"] = "The panel froze, but your answer still counts."
        request_usage, panel_usage = recorder.USAGE.get(), current.get("usage")
        if request_usage is not None and panel_usage:
            for key in ("input_tokens", "output_tokens", "calls"):
                request_usage[key] += panel_usage[key]
        correct = current["correct"]
        choices = {name: (picks.get(name) or {}).get("choice") for name in self.players if name != "you"}
        mine = current["answers"].get("you")
        choices["you"] = mine["choice"] if mine and not late else None
        fast = {"you"} if mine and mine["seconds"] <= rules.FAST_SECONDS and not late else set()
        checker = (picks.get("fact_checker") or {}).get("choice")
        disputed = checker is not None and checker != correct
        if disputed:
            logs.log_event("WARNING", "round_disputed", game="quiz", game_id=self.id, round=current["number"])
            gained = {}
        else:
            before = dict(self.scores)
            self.scores = rules.score(self.scores, correct, choices, fast)
            gained = {p: self.scores[p] - before[p] for p in self.players}
        record = {"number": current["number"], "question": current["question"], "options": current["options"],
                  "correct": correct, "explanation": current["explanation"], "late": late, "disputed": disputed,
                  "host": picks.get("host", ""), "choices": choices, "gained": gained,
                  "reasons": {name: (picks.get(name) or {}).get("reason", "") for name in self.players if name != "you"}}
        self.rounds.append(record)
        self.current = None
        self.status = "finished" if self.number >= rules.ROUNDS else "between"
        if self.status == "finished":
            logs.log_event("INFO", "game_finished", game="quiz", game_id=self.id, points=self.scores.get("you", 0))
        return self.view()

    def view(self):
        view = {"id": self.id, "topic": self.topic, "status": self.status, "round": self.number,
                "rounds_total": rules.ROUNDS, "scores": dict(self.scores), "players": self.players,
                "history": self.rounds, "answer_seconds": rules.ANSWER_SECONDS}
        if self.current:
            left = rules.ANSWER_SECONDS - (self.clock() - self.current["asked_at"])
            view["question"] = {"number": self.current["number"], "question": self.current["question"],
                                "options": self.current["options"], "seconds_left": max(0, round(left, 1)),
                                "answered": "you" in self.current["answers"]}
        return view

    def result(self):
        if self.status != "finished":
            return None
        return {"game_ref": self.id, "outcome": "finished", "points": self.scores.get("you", 0), "effort": 1}


class Games:
    KEEP_SECONDS = 4 * 3600

    def __init__(self, ai_factory):
        self.ai_factory = ai_factory
        self.games = {}
        self._ai = None

    def ai(self):
        if self._ai is None:
            self._ai = self.ai_factory()
        return self._ai

    def new(self, owner, topic):
        try:
            game = Game(topic, rules.PLAYERS, self.ai(), owner)
        except rules.BadMove as error:
            logs.log_event("WARNING", "input_rejected", game="quiz", reason=str(error))
            raise GameError(400, str(error))
        self.expire()
        self.games[game.id] = game
        logs.log_event("INFO", "game_started", game="quiz", game_id=game.id)
        return game

    def get(self, game_id, owner):
        game = self.games.get(game_id)
        if not game or game.owner != owner:
            raise GameError(404, "There is no such game.")
        return game

    def latest(self, owner):
        mine = [g for g in self.games.values() if g.owner == owner and g.status != "finished"]
        return max(mine, key=lambda g: g.created) if mine else None

    def expire(self):
        for game_id in [g.id for g in self.games.values() if time.time() - g.created > self.KEEP_SECONDS]:
            self.games.pop(game_id, None)

    def forget(self, owner):
        mine = [game_id for game_id, game in self.games.items() if game.owner == owner]
        for game_id in mine:
            self.games.pop(game_id)
        return len(mine)
