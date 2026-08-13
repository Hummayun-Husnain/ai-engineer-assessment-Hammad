from pydantic import BaseModel, Field, field_validator


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000)

    @field_validator("question")
    @classmethod
    def question_not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("question must not be blank")
        return v


class Source(BaseModel):
    type: str  # "superhero_api" | "movie_dataset" | "none"
    detail: str  # e.g. the hero name looked up, or the movie title matched


class AskResponse(BaseModel):
    answer: str
    sources: list[Source]
