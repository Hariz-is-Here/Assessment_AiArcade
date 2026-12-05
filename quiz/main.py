import paths  # noqa: F401

from fastapi import Depends
from pydantic import BaseModel, Field, StrictInt

import rules
from ai import QuizAI
from arcade import flag, from_gateway, int_setting, service_host
from engine import Games
from service import GameError, make_app, with_meta

app = make_app("quiz")
games = Games(lambda: QuizAI(leak=flag("QUIZ_LEAK_DEMO", False)))


class NewGameBody(BaseModel):
    topic: str = Field(max_length=60)


class AnswerBody(BaseModel):
    choice: StrictInt


@app.get("/topics")
def topics(player=Depends(from_gateway)):
    return {"topics": rules.TOPICS, "rounds": rules.ROUNDS, "answer_seconds": rules.ANSWER_SECONDS,
            "points": rules.POINTS, "fast_bonus": rules.FAST_BONUS, "fast_seconds": rules.FAST_SECONDS}


@app.post("/games")
def new_game(body: NewGameBody, player=Depends(from_gateway)):
    return with_meta(games.new(player, body.topic).view())


@app.get("/games/latest")
def latest(player=Depends(from_gateway)):
    game = games.latest(player)
    return {"game": game.view() if game else None}


@app.get("/games/{game_id}")
def get_game(game_id: str, player=Depends(from_gateway)):
    return games.get(game_id, player).view()


@app.post("/games/{game_id}/round")
async def next_round(game_id: str, player=Depends(from_gateway)):
    game = games.get(game_id, player)
    view = await game.next_round()
    return with_meta(view, game.result())


@app.post("/games/{game_id}/answer")
async def answer(game_id: str, body: AnswerBody, player=Depends(from_gateway)):
    game = games.get(game_id, player)
    try:
        view = await game.answer("you", body.choice)
    except rules.BadMove as error:
        raise GameError(400, str(error))
    return with_meta(view, game.result())


@app.post("/internal/forget")
def forget(player=Depends(from_gateway)):
    return {"forgotten": games.forget(player)}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=service_host(), port=int_setting("QUIZ_PORT", 8303), server_header=False)
