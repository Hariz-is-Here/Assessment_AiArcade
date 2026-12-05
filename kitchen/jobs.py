import contextvars
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

import logs
import recorder
from arcade import int_setting
from service import GameError

JOB_TIMEOUT_SECONDS = int_setting("KITCHEN_JOB_TIMEOUT_SECONDS", 240)
KEEP_SECONDS = 3600


class Jobs:
    def __init__(self, cook, workers=4):
        self.cook = cook
        self.jobs = {}
        self.running = {}
        self.lock = threading.Lock()
        self.pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="kitchen")

    def start(self, player, order):
        with self.lock:
            self.expire()
            current = self.running.get(player)
            if current and self.jobs[current]["status"] in ("queued", "running"):
                raise GameError(409, "Your dish is still cooking. Wait for it to finish before ordering again.", "busy")
            job_id = uuid.uuid4().hex
            job = {"id": job_id, "owner": player, "status": "queued", "progress": ["Order received."],
                   "created": time.time(), "order": order, "dish": None, "rounds": [], "reason": "", "attempts": 0,
                   "redos": 0, "usage": None, "reported": False}
            self.jobs[job_id] = job
            self.running[player] = job_id
        context = contextvars.copy_context()
        self.pool.submit(context.run, self.work, job)
        logs.log_event("INFO", "job_started", game="kitchen", game_id=job_id)
        return job

    def work(self, job):
        try:
            from crewai.events.utils.console_formatter import set_suppress_console_output
            set_suppress_console_output(True)
        except ImportError:
            pass
        job["usage"] = recorder.start_usage()
        job["status"] = "running"

        def progress(text):
            if job["status"] == "running":
                job["progress"].append(text)

        try:
            state = self.cook(job["order"], progress)
        except Exception as error:
            if job["status"] == "running":
                job["status"] = "failed"
                job["reason"] = "The kitchen had a problem (the AI did not answer properly). Nothing was served. Try again."
                job["progress"].append(job["reason"])
            detail = {"missing_module": getattr(error, "name", "")} if isinstance(error, ImportError) else {}
            logs.log_event("WARNING", "job_failed", game="kitchen", game_id=job["id"], error=type(error).__name__, **detail)
            return
        if job["status"] != "running":
            return
        job.update(rounds=state.rounds, reason=state.reason, attempts=state.attempt,
                   redos=max(0, state.attempt - 1), dish=state.served, rejected=state.rejected,
                   set_aside=state.set_aside, usable=state.usable)
        job["status"] = state.outcome or "refused"
        logs.log_event("INFO", "job_finished", game="kitchen", game_id=job["id"], outcome=job["status"],
                       redos=job["redos"])

    def get(self, job_id, player):
        job = self.jobs.get(job_id)
        if not job or job["owner"] != player:
            raise GameError(404, "There is no such order.")
        if job["status"] in ("queued", "running") and time.time() - job["created"] > JOB_TIMEOUT_SECONDS:
            job["status"] = "failed"
            job["reason"] = "The kitchen took too long. Nothing was served. Try again."
            job["progress"].append(job["reason"])
            logs.log_event("WARNING", "job_timeout", game="kitchen", game_id=job_id)
        return job

    def current(self, player):
        job_id = self.running.get(player)
        return self.jobs.get(job_id) if job_id else None

    def expire(self):
        old = [job_id for job_id, job in self.jobs.items()
               if job["status"] not in ("queued", "running") and time.time() - job["created"] > KEEP_SECONDS]
        for job_id in old:
            owner = self.jobs.pop(job_id)["owner"]
            if self.running.get(owner) == job_id:
                self.running.pop(owner, None)

    def forget(self, player):
        with self.lock:
            mine = [job_id for job_id, job in self.jobs.items() if job["owner"] == player]
            for job_id in mine:
                self.jobs[job_id]["owner"] = "forgotten"
                self.jobs[job_id]["order"] = {}
            self.running.pop(player, None)
        return len(mine)


def view(job):
    public = {key: job.get(key) for key in ("id", "status", "progress", "reason", "attempts", "redos", "dish",
                                            "rejected", "set_aside", "usable")}
    public["rounds"] = [{"attempt": r["attempt"], "title": r["recipe"]["title"], "allergy_check": r.get("allergy_check"),
                         "score": (r.get("verdict") or {}).get("score"),
                         "comment": (r.get("verdict") or {}).get("comment")} for r in job.get("rounds", [])]
    public["finished"] = job["status"] in ("served", "refused", "failed")
    return public


def result(job):
    if job["status"] not in ("served", "refused"):
        return None
    score = (job["dish"] or {}).get("verdict", {}).get("score", 0) if job["status"] == "served" else 0
    return {"game_ref": job["id"], "outcome": job["status"], "points": score, "effort": job["redos"]}
