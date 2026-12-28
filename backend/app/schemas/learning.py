from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictBool, model_validator

Kind = Literal["summary", "notes", "quiz", "practice", "flashcards"]
Format = Literal["mcq", "true_false", "descriptive"]
Short = Annotated[str, Field(min_length=1, max_length=240)]
Text = Annotated[str, Field(min_length=1, max_length=1600)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Generate(Strict):
    kind: Kind
    document_ids: list[UUID] = Field(min_length=1, max_length=4)
    topic: str = Field(default="", max_length=180)
    first_page: int | None = Field(None, ge=1, le=1000)
    last_page: int | None = Field(None, ge=1, le=1000)
    count: int = Field(5, ge=1, le=10)
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    format: Literal["mcq", "true_false", "descriptive", "mixed"] = "mixed"
    style: Literal["topic", "exam"] = "exam"

    @model_validator(mode="after")
    def valid_scope(self):
        if len(set(self.document_ids)) != len(self.document_ids):
            raise ValueError("Duplicate document")
        if self.first_page is not None or self.last_page is not None:
            if (not self.first_page or not self.last_page or self.first_page > self.last_page
                    or len(self.document_ids) != 1 or self.kind != "summary" or self.topic):
                raise ValueError("Choose one document and a complete chapter range")
        if self.kind == "practice" and self.style == "topic" and not self.topic:
            raise ValueError("Topic required")
        return self


class Evidence(Strict):
    source: str = Field(pattern=r"^S[1-9][0-9]?$")
    quote: str = Field(min_length=1, max_length=500)


class Section(Evidence):
    heading: Short
    subheading: Short
    text: Text
    concept: Short
    definition: Text | None = None
    revision: Text


class Card(Evidence):
    front: Short
    back: Text


class Question(Evidence):
    format: Format
    question: Text
    options: list[Short] = Field(max_length=4)
    answer: Text
    explanation: Text

    @model_validator(mode="after")
    def valid_answer(self):
        if self.format == "mcq":
            if len({v.casefold() for v in self.options}) != 4 or self.answer not in self.options:
                raise ValueError("Expected four distinct options and one matching answer")
        elif self.format == "true_false":
            if self.options != ["True", "False"] or self.answer not in self.options:
                raise ValueError("Expected true or false")
        elif self.options:
            raise ValueError("Descriptive questions have no choices")
        return self


class Sections(Strict):
    items: list[Section] = Field(min_length=1, max_length=8)


class Cards(Strict):
    items: list[Card] = Field(min_length=1, max_length=10)


class Questions(Strict):
    items: list[Question] = Field(min_length=1, max_length=10)


class Attempt(Strict):
    self_marks: dict[int, StrictBool] = Field(default_factory=dict, max_length=10)
    answers: list[Text] = Field(min_length=1, max_length=10)


class EditCard(Strict):
    front: Short
    back: Text


class Review(Strict):
    correct: StrictBool
