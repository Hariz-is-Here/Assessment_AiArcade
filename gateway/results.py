import time
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, case, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, mapped_column

import logs
from db import Base, User, now

GAMES = ["mystery", "kitchen", "quiz"]
BOARD_SIZE = 10
CACHE_SECONDS = 30
RANKING = {
    "mystery": "Most cases solved, then fewest questions used across solved cases",
    "kitchen": "Highest total critic score for served dishes, then fewest redos",
    "quiz": "Most total points across finished games, then most games finished",
}
COLUMNS = {
    "mystery": ("Cases solved", "Questions used"),
    "kitchen": ("Critic points", "Redos"),
    "quiz": ("Points", "Games finished"),
}
OUTCOMES = {"mystery": {"won", "lost"}, "kitchen": {"served", "refused"}, "quiz": {"finished"}}

_cache = {}


class Result(Base):
    __tablename__ = "results"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    game: Mapped[str] = mapped_column(String(10))
    game_ref: Mapped[str] = mapped_column(String(80), unique=True)
    outcome: Mapped[str] = mapped_column(String(10))
    points: Mapped[int]
    effort: Mapped[int]
    finished_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


Index("results_game_user", Result.game, Result.user_id)


def record_result(db, user_id, game, game_ref, outcome, points, effort):
    if game not in GAMES or outcome not in OUTCOMES[game]:
        logs.log_event("WARNING", "result_rejected", game=game, reason="bad outcome")
        return False
    ref = f"{game}:{str(game_ref)[:60]}"
    if db.scalar(select(Result.id).where(Result.game_ref == ref)):
        return False
    db.add(Result(user_id=user_id, game=game, game_ref=ref, outcome=outcome,
                  points=max(0, int(points)), effort=max(0, int(effort))))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return False
    _cache.pop(game, None)
    logs.log_event("INFO", "result_recorded", game=game, outcome=outcome, points=int(points))
    return True


def ranking_query(game):
    if game == "mystery":
        primary = func.sum(case((Result.outcome == "won", 1), else_=0))
        secondary = func.sum(case((Result.outcome == "won", Result.effort), else_=0))
        order = (primary.desc(), secondary.asc())
    elif game == "kitchen":
        primary = func.sum(case((Result.outcome == "served", Result.points), else_=0))
        secondary = func.sum(Result.effort)
        order = (primary.desc(), secondary.asc())
    else:
        primary = func.sum(Result.points)
        secondary = func.count(Result.id)
        order = (primary.desc(), secondary.desc())
    return (select(User.id, User.username, User.game_id, primary.label("primary"), secondary.label("secondary"))
            .join(Result, Result.user_id == User.id).where(Result.game == game)
            .group_by(User.id, User.username, User.game_id).order_by(*order, User.username.asc()))


def full_ranking(db, game):
    cached = _cache.get(game)
    if cached and time.time() - cached[0] < CACHE_SECONDS:
        return cached[1]
    rows = [{"rank": index + 1, "user_id": row.id, "username": row.username, "game_id": row.game_id,
             "primary": int(row.primary or 0), "secondary": int(row.secondary or 0)}
            for index, row in enumerate(db.execute(ranking_query(game)))]
    _cache[game] = (time.time(), rows)
    return rows


def public_row(row):
    return {key: row[key] for key in ("rank", "username", "game_id", "primary", "secondary")}


def board(db, game, player_id):
    rows = full_ranking(db, game)
    mine = next((row for row in rows if row["user_id"] == player_id), None)
    return {"game": game, "rule": RANKING[game], "columns": list(COLUMNS[game]),
            "top": [public_row(row) for row in rows[:BOARD_SIZE]],
            "you": public_row(mine) if mine else None, "players": len(rows)}


def clear_cache():
    _cache.clear()
