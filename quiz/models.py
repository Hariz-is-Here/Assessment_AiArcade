from pydantic import BaseModel, Field


class Question(BaseModel):
    question: str = Field(min_length=5, max_length=300)
    options: list[str] = Field(min_length=4, max_length=4)
    correct: int = Field(ge=0, le=3)
    explanation: str = Field(default="", max_length=300)


class Answer(BaseModel):
    choice: int = Field(ge=0, le=3)
    reason: str = Field(max_length=300)


class HostLine(BaseModel):
    line: str = Field(max_length=300)
