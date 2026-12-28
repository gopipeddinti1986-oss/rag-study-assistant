from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class CreateConversation(Input):
    history_id: int | None = Field(None, gt=0, le=2147483647)
    title: str = Field(default="New conversation", min_length=1, max_length=120)
    document_id: UUID | None = None


class UpdateConversation(Input):
    title: str | None = Field(None, min_length=1, max_length=120)
    document_id: UUID | None = None

    @model_validator(mode="after")
    def check_fields(self):
        if not self.model_fields_set or ("title" in self.model_fields_set and self.title is None):
            raise ValueError("Provide a title or document selection")
        return self


class Turn(Input):
    question: str = Field(min_length=1, max_length=4000)
    revision: int | None = Field(None, ge=0)
