import threading
import uuid
from collections import defaultdict

from langgraph.types import Command

import case
import guard
import logs
from arcade import data_dir, setting
from graph import build_graph
from llm import ModelUnavailable
from service import GameError

MODEL_DOWN = "The suspect is lost for words (the AI did not answer). Nothing was used up. Try again."


def make_checkpointer():
    url = setting("MYSTERY_DB_URL", "")
    if url.startswith("postgres"):
        from langgraph.checkpoint.postgres import PostgresSaver
        from psycopg.rows import dict_row
        from psycopg_pool import ConnectionPool
        pool = ConnectionPool(url.replace("+psycopg", ""), min_size=1, max_size=10, timeout=15, open=True,
                              kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row})
        pool.wait(timeout=30)
        saver = PostgresSaver(pool)
        saver.setup()
        return saver
    import sqlite3
    from langgraph.checkpoint.sqlite import SqliteSaver
    path = url.removeprefix("sqlite:///") if url else str(data_dir() / "mystery.db")
    return SqliteSaver(sqlite3.connect(path, check_same_thread=False))


def bad_input(message):
    logs.log_event("WARNING", "input_rejected", game="mystery", reason=message)
    return GameError(400, message)


class Games:
    def __init__(self, checkpointer=None):
        self.saver = checkpointer or make_checkpointer()
        self.graph = build_graph(self.saver)
        self.locks = defaultdict(threading.Lock)

    def config(self, game_id, owner):
        return {"configurable": {"thread_id": game_id}, "metadata": {"owner": owner}}

    def snapshot(self, game_id, player):
        snap = self.graph.get_state(self.config(game_id, player))
        if not snap.values or snap.values.get("owner") != player:
            raise GameError(404, "There is no such case.")
        return snap

    @staticmethod
    def pending(snap):
        return any(task.interrupts for task in snap.tasks)

    def check_open(self, snap):
        if snap.values.get("status") != "playing":
            raise GameError(409, "This case is closed. Start a new one.")
        if self.pending(snap):
            raise GameError(409, "First answer the question: are you sure about your accusation?")

    @staticmethod
    def check_budget(values, uses_question=True):
        if uses_question and values.get("questions_used", 0) >= case.MAX_QUESTIONS:
            raise GameError(409, "You have no questions left. Search the rooms you have not seen, or make your accusation.")
        if not guard.within_budget(values.get("questions_used", 0), values.get("tokens_used", 0),
                                   case.MAX_QUESTIONS + 1, case.MAX_TOKENS_PER_GAME):
            raise GameError(409, "This case has used its AI budget. Time to make your accusation.")

    def new(self, player):
        game_id = uuid.uuid4().hex
        self.graph.invoke({"turn": {"action": "new", "owner": player}}, self.config(game_id, player))
        logs.log_event("INFO", "game_started", game="mystery", game_id=game_id)
        return self.view(game_id, player)

    def latest(self, player):
        seen = {}
        for checkpoint in self.saver.list(None, filter={"owner": player}):
            thread = checkpoint.config["configurable"]["thread_id"]
            seen.setdefault(thread, checkpoint.checkpoint.get("ts", ""))
        for thread, _ in sorted(seen.items(), key=lambda pair: pair[1], reverse=True):
            snap = self.graph.get_state(self.config(thread, player))
            if snap.values.get("status") == "playing":
                return self.view(thread, player, snap)
        return None

    def ask(self, game_id, player, suspect, question):
        if suspect not in case.SUSPECTS:
            raise bad_input("Pick one of the suspects.")
        try:
            question = guard.clean_input(question, case.MAX_QUESTION_LENGTH)
        except guard.BadInput as error:
            raise bad_input(str(error))
        lock = self.locks[game_id]
        with lock:
            snap = self.snapshot(game_id, player)
            self.check_open(snap)
            self.check_budget(snap.values)
        turn = {"turn": {"action": "ask", "suspect": suspect, "question": question}}

        def events():
            with lock:
                try:
                    for mode, chunk in self.graph.stream(turn, self.config(game_id, player), stream_mode=["custom"]):
                        yield chunk
                except ModelUnavailable:
                    logs.log_event("WARNING", "model_failed", game="mystery", game_id=game_id, step="interrogate")
                    yield {"type": "error", "message": MODEL_DOWN}
                yield {"type": "done", "game": self.view(game_id, player)}
        return events()

    def run(self, game_id, player, turn, uses_model=True, uses_question=True):
        with self.locks[game_id]:
            snap = self.snapshot(game_id, player)
            self.check_open(snap)
            if uses_model:
                self.check_budget(snap.values, uses_question)
            try:
                self.graph.invoke({"turn": turn}, self.config(game_id, player))
            except ModelUnavailable:
                logs.log_event("WARNING", "model_failed", game="mystery", game_id=game_id, step=turn["action"])
                raise GameError(503, MODEL_DOWN)
            return self.view(game_id, player)

    def search(self, game_id, player, room):
        if room not in case.ROOMS:
            raise bad_input("Pick one of the rooms.")
        snap = self.snapshot(game_id, player)
        if room in snap.values.get("searched", []):
            raise GameError(409, f"You already searched the {case.ROOMS[room]['name']}.")
        return self.run(game_id, player, {"action": "search", "room": room}, uses_question=False)

    def files(self, game_id, player, question):
        try:
            question = guard.clean_input(question, case.MAX_QUESTION_LENGTH)
        except guard.BadInput as error:
            raise bad_input(str(error))
        return self.run(game_id, player, {"action": "files", "question": question})

    def accuse(self, game_id, player, suspect, weapon):
        if suspect not in case.SUSPECTS or weapon not in case.WEAPONS:
            raise bad_input("Pick one suspect and one weapon.")
        return self.run(game_id, player, {"action": "accuse", "suspect": suspect, "weapon": weapon}, uses_model=False)

    def confirm(self, game_id, player, sure):
        with self.locks[game_id]:
            snap = self.snapshot(game_id, player)
            if not self.pending(snap):
                raise GameError(409, "There is no accusation waiting for an answer.")
            self.graph.invoke(Command(resume=bool(sure)), self.config(game_id, player))
            view = self.view(game_id, player)
        if view["status"] in ("won", "lost"):
            logs.log_event("INFO", "game_finished", game="mystery", game_id=game_id, outcome=view["status"])
        return view

    def view(self, game_id, player, snap=None):
        snap = snap or self.snapshot(game_id, player)
        values = snap.values
        waiting = self.pending(snap)
        view = {
            "id": game_id, "status": "confirm" if waiting else values.get("status", "playing"),
            "history": values.get("history", [])[-80:],
            "clues": [{"room": case.ROOMS[case.CLUE_ROOM[c]]["name"], "text": case.clue_texts([c])[0]}
                      for c in values.get("clues", [])],
            "searched": values.get("searched", []),
            "questions_used": values.get("questions_used", 0),
            "questions_left": max(0, case.MAX_QUESTIONS - values.get("questions_used", 0)),
        }
        if waiting:
            ask = next(task.interrupts[0].value for task in snap.tasks if task.interrupts)
            view["pending"] = {"question": ask["question"], "suspect": ask["suspect"], "weapon": ask["weapon"]}
        return view

    @staticmethod
    def result(view):
        if view["status"] not in ("won", "lost"):
            return None
        return {"game_ref": view["id"], "outcome": view["status"], "points": 1 if view["status"] == "won" else 0,
                "effort": view["questions_used"]}

    def forget(self, player):
        threads = {c.config["configurable"]["thread_id"] for c in self.saver.list(None, filter={"owner": player})}
        for thread in threads:
            self.saver.delete_thread(thread)
        return len(threads)
