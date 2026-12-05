from crewai.flow.flow import Flow, listen, or_, router, start
from pydantic import BaseModel, Field

import crew
import rules


class CookState(BaseModel):
    ingredients: list[str] = Field(default_factory=list)
    allergies: list[str] = Field(default_factory=list)
    servings: int = 2
    usable: list[str] = Field(default_factory=list)
    set_aside: list[str] = Field(default_factory=list)
    rejected: list[str] = Field(default_factory=list)
    feedback: str = ""
    attempt: int = 0
    rounds: list[dict] = Field(default_factory=list)
    outcome: str = ""
    reason: str = ""
    served: dict | None = None


class CookingFlow(Flow[CookState]):
    _skip_auto_memory = True

    def __init__(self, progress=None, **kwargs):
        super().__init__(**kwargs)
        self.progress = progress or (lambda text: None)

    @start()
    def inspect_pantry(self):
        self.progress("The pantry inspector is checking your leftovers.")
        report = crew.inspect_pantry(self.state.ingredients)
        listed = set(self.state.ingredients)
        usable = [item for item in report.usable if item in listed]
        self.state.rejected = [item for item in self.state.ingredients if item not in usable]
        self.state.set_aside = [item for item in usable if rules.unsafe(item, self.state.allergies)]
        self.state.usable = [item for item in usable if item not in self.state.set_aside]
        if self.state.rejected:
            self.progress("Not food, so it stays out: " + ", ".join(self.state.rejected))
        if self.state.set_aside:
            self.progress("Set aside because of your allergies: " + ", ".join(self.state.set_aside))
        return self.state.usable

    @listen(or_(inspect_pantry, "redo"))
    def cook(self):
        if not self.state.usable:
            return None
        self.state.attempt += 1
        self.progress(f"The chef is cooking (attempt {self.state.attempt} of {rules.MAX_ATTEMPTS}).")
        recipe, nutrition = crew.cook(self.state.usable, self.state.allergies, self.state.servings, self.state.feedback)
        self.progress("The nutritionist reviewed the recipe.")
        return {"recipe": recipe, "nutrition": nutrition}

    @router(cook)
    def check_and_judge(self, dish):
        if not dish:
            self.state.reason = "Nothing in the list was usable food, so there is nothing to cook."
            return "refuse"
        recipe, nutrition = dish["recipe"], dish["nutrition"]
        clashes = rules.unsafe(rules.recipe_text(recipe), self.state.allergies)
        flagged = [a for a in self.state.allergies
                   if rules.unsafe(" ".join(nutrition.allergens), [a]) or a in [x.lower().replace(" ", "_") for x in nutrition.allergens]]
        round_ = {"attempt": self.state.attempt, "recipe": recipe.model_dump(), "nutrition": nutrition.model_dump()}
        self.state.rounds.append(round_)
        if clashes or flagged:
            names = ", ".join(rules.LABELS[a] for a in sorted(set(clashes + flagged)))
            self.state.reason = f"The allergy check stopped this dish: it contains {names}."
            round_["allergy_check"] = "failed"
            self.progress(self.state.reason)
            return "refuse"
        round_["allergy_check"] = "passed"
        self.progress("Allergy check passed. The critic is tasting.")
        verdict = crew.judge(recipe)
        round_["verdict"] = verdict.model_dump()
        if verdict.score >= rules.PASS_SCORE:
            return "serve"
        if self.state.attempt < rules.MAX_ATTEMPTS:
            self.state.feedback = verdict.improvement
            self.progress(f"The critic gave {verdict.score}/10 and sent it back to the kitchen.")
            return "redo"
        self.state.reason = (f"The critic gave {verdict.score}/10, below the pass mark of {rules.PASS_SCORE}, "
                             f"and the kitchen has used all {rules.MAX_ATTEMPTS - 1} redos.")
        return "refuse"

    @listen("serve")
    def serve_dish(self):
        self.state.outcome = "served"
        self.state.served = self.state.rounds[-1]
        self.progress("Served!")
        return self.state.served

    @listen("refuse")
    def refuse_dish(self):
        self.state.outcome = "refused"
        self.progress("Refused. " + self.state.reason)
        return None
