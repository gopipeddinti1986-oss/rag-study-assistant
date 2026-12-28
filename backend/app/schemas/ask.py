from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class AskRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    document_id: UUID | None = None
    page: int | None = Field(None, ge=1, le=1000)
    top_k: int | None = Field(None, ge=1, le=20)
    question: str = Field(min_length=1, max_length=4000)
