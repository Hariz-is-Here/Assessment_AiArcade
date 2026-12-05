import paths  # noqa: F401

from fastapi import Depends
from pydantic import BaseModel, Field

import llm  # noqa: F401
import logs
import rules
from arcade import from_gateway, int_setting, service_host
from flow import CookingFlow
from jobs import Jobs, result, view
from service import GameError, make_app, with_meta

app = make_app("kitchen")


class OrderBody(BaseModel):
    ingredients: list[str] | str
    allergies: list[str] = Field(default_factory=list, max_length=12)
    servings: int = 2


def cook(order, progress):
    flow = CookingFlow(progress=progress)
    flow.kickoff(inputs={"ingredients": order["ingredients"], "allergies": order["allergies"],
                         "servings": order["servings"]})
    return flow.state


jobs = Jobs(cook)


@app.get("/options")
def options(player=Depends(from_gateway)):
    return {"allergies": [{"id": key, "label": label} for key, label in rules.LABELS.items()],
            "max_ingredients": rules.MAX_INGREDIENTS, "pass_score": rules.PASS_SCORE,
            "max_redos": rules.MAX_ATTEMPTS - 1, "max_servings": rules.MAX_SERVINGS}


@app.post("/orders")
def order(body: OrderBody, player=Depends(from_gateway)):
    too_long = (len(body.ingredients) > 600 if isinstance(body.ingredients, str)
                else len(body.ingredients) > 30 or any(len(item) > 60 for item in body.ingredients))
    if too_long:
        raise GameError(400, "That list is too long. Keep it to a few leftovers.")
    try:
        ingredients, dropped = rules.clean_ingredients(body.ingredients)
        allergies = rules.clean_allergies(body.allergies)
        servings = rules.clean_servings(body.servings)
    except rules.BadOrder as error:
        logs.log_event("WARNING", "input_rejected", game="kitchen", reason=str(error))
        raise GameError(400, str(error))
    if dropped:
        logs.log_event("WARNING", "input_rejected", game="kitchen", reason="items dropped", count=len(dropped))
    job = jobs.start(player, {"ingredients": ingredients, "allergies": allergies, "servings": servings})
    body = view(job)
    body["dropped"] = dropped
    return with_meta(body)


@app.get("/orders/current")
def current(player=Depends(from_gateway)):
    job = jobs.current(player)
    return {"order": view(job) if job else None}


@app.get("/orders/{job_id}")
def get_order(job_id: str, player=Depends(from_gateway)):
    job = jobs.get(job_id, player)
    body = view(job)
    finished = result(job)
    if body["finished"] and not job["reported"]:
        job["reported"] = True
        usage = job["usage"] or {"input_tokens": 0, "output_tokens": 0, "calls": 0}
        body["_meta"] = {"tokens": {"input": usage["input_tokens"], "output": usage["output_tokens"]},
                         "calls": usage["calls"]}
        if finished:
            body["_meta"]["result"] = finished
    elif finished:
        body["_meta"] = {"result": finished}
    return body


@app.post("/internal/forget")
def forget(player=Depends(from_gateway)):
    return {"forgotten": jobs.forget(player)}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=service_host(), port=int_setting("KITCHEN_PORT", 8302), server_header=False)
