import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.config import ALLOWED_ORIGIN, require_keys
from app.schemas import AskRequest, AskResponse
from app.services.assistant import answer_question
from app.clients.groq_client import GroqAPIError

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ai-engineer-assessment")


@asynccontextmanager
async def lifespan(_: FastAPI):
    problems = require_keys()
    if problems:
        # Don't crash the process -- /ask will just return a clear 500
        # instead of a confusing provider error. Loud log so it's obvious
        # in local dev / CI why calls are failing.
        for p in problems:
            logger.warning("Config problem: %s", p)
    yield


app = FastAPI(
    title="AI Engineer Assessment - Chatbot API",
    description="Answers questions about superheroes and a local movie dataset.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[ALLOWED_ORIGIN],
    allow_methods=["POST"],
    allow_headers=["Content-Type"],
)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.post("/ask", response_model=AskResponse)
async def ask(request: AskRequest) -> AskResponse:
    problems = require_keys()
    if problems:
        raise HTTPException(status_code=500, detail="; ".join(problems))

    try:
        answer, sources = await answer_question(request.question)
    except GroqAPIError as exc:
        logger.exception("Groq API failure")
        raise HTTPException(status_code=502, detail=f"LLM provider error: {exc}") from exc
    except Exception as exc:  # noqa: BLE001 - last-resort safety net
        logger.exception("Unhandled error answering question")
        raise HTTPException(status_code=500, detail="Internal error answering question") from exc

    if not answer:
        raise HTTPException(status_code=502, detail="LLM returned an empty answer")

    return AskResponse(answer=answer, sources=sources)
