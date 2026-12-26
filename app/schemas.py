from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

MAX_QUESTION_CHARS = 600
MAX_TURN_CHARS = 2000
MAX_HISTORY_TURNS = 12

QuestionText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_QUESTION_CHARS)
]
TurnText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_TURN_CHARS)
]


class Turn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "assistant"]
    content: TurnText


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: QuestionText
    history: list[Turn] = Field(default_factory=list, max_length=MAX_HISTORY_TURNS)
