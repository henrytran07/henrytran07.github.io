from typing import Annotated, Literal, Optional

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
PageId = Annotated[str, StringConstraints(max_length=80, pattern=r"^[a-z0-9-]*$")]


class Turn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "assistant"]
    content: TurnText


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: QuestionText
    history: list[Turn] = Field(default_factory=list, max_length=MAX_HISTORY_TURNS)
    page: Optional[PageId] = None


class Action(BaseModel):
    type: Literal["navigate", "scroll", "open_project", "open_publication"]
    target: str


class Answer(BaseModel):
    reply: str
    message: str
    action: Optional[Action] = None
    cards: list[str] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
    source: Literal["router", "model", "fallback"] = "model"
