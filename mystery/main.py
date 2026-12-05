import paths  # noqa: F401

import json

from fastapi import Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

import case
from arcade import from_gateway, int_setting, service_host
from games import Games
from service import GameError, make_app, with_meta

app = make_app("mystery")
_games = []


def games():
    if not _games:
        _games.append(Games())
    return _games[0]


class AskBody(BaseModel):
    suspect: str = Field(max_length=10)
    question: str = Field(max_length=2000)


class SearchBody(BaseModel):
    room: str = Field(max_length=10)


class FilesBody(BaseModel):
    question: str = Field(max_length=2000)


class AccuseBody(BaseModel):
    suspect: str = Field(max_length=10)
    weapon: str = Field(max_length=10)


class ConfirmBody(BaseModel):
    confirm: bool


@app.get("/case")
def public_case(player=Depends(from_gateway)):
    return case.page_view()


@app.post("/games")
def new_game(player=Depends(from_gateway)):
    return with_meta(games().new(player))


@app.get("/games/latest")
def latest_game(player=Depends(from_gateway)):
    return {"game": games().latest(player)}


@app.get("/games/{game_id}")
def get_game(game_id: str, player=Depends(from_gateway)):
    return games().view(game_id, player)


@app.post("/games/{game_id}/ask")
def ask(game_id: str, body: AskBody, player=Depends(from_gateway)):
    events = games().ask(game_id, player, body.suspect, body.question)

    def lines():
        for event in events:
            if event.get("type") == "done":
                yield json.dumps({"type": "_meta", "meta": with_meta({})["_meta"]}) + "\n"
            yield json.dumps(event) + "\n"
    return StreamingResponse(lines(), media_type="application/x-ndjson")


@app.post("/games/{game_id}/search")
def search(game_id: str, body: SearchBody, player=Depends(from_gateway)):
    return with_meta(games().search(game_id, player, body.room))


@app.post("/games/{game_id}/files")
def files(game_id: str, body: FilesBody, player=Depends(from_gateway)):
    return with_meta(games().files(game_id, player, body.question))


@app.post("/games/{game_id}/accuse")
def accuse(game_id: str, body: AccuseBody, player=Depends(from_gateway)):
    return with_meta(games().accuse(game_id, player, body.suspect, body.weapon))


@app.post("/games/{game_id}/confirm")
def confirm(game_id: str, body: ConfirmBody, player=Depends(from_gateway)):
    view = games().confirm(game_id, player, body.confirm)
    return with_meta(view, Games.result(view))


@app.post("/internal/forget")
def forget(player=Depends(from_gateway)):
    return {"forgotten": games().forget(player)}


def serve():
    import uvicorn
    games()
    uvicorn.run(app, host=service_host(), port=int_setting("MYSTERY_PORT", 8301), server_header=False)


if __name__ == "__main__":
    serve()
