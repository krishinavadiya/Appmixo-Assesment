import logging
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator
from app.services.rag_service import answer_question

log = logging.getLogger(__name__)
router = APIRouter()


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)

    @field_validator("question")
    @classmethod
    def validate_non_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("Question must contain at least 3 non-whitespace characters.")
        return cleaned


@router.post("/ask")
def ask(body: AskRequest):
    try:
        return answer_question(body.question)
    except RuntimeError as exc:
        log.error("Service dependency failure on /ask: %s", exc)
        raise HTTPException(
            status_code=503,
            detail="The question-answering service is temporarily unavailable. Please try again later.",
        ) from exc
    except Exception as exc:
        log.exception("Unexpected failure on /ask")
        raise HTTPException(
            status_code=500,
            detail="An unexpected error occurred while processing your question.",
        ) from exc
