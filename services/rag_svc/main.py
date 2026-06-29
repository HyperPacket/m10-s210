"""Mock downstream RAG service."""
from fastapi import FastAPI

from contextlib import asynccontextmanager
from fastapi import FastAPI
from pydantic import BaseModel, Field
from typing import List

class RAGRequest(BaseModel):
    question: str = Field(..., min_length=1)

class Citation(BaseModel):
    chunk_id: int
    score: float

class RAGResponse(BaseModel):
    answer: str
    citations: List[Citation]
    confidence: float
    service: str = "rag_svc"

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Mock initialization logic
    yield
    # Mock cleanup logic

app = FastAPI(title="rag_svc", lifespan=lifespan)


@app.post("/rag/answer", response_model=RAGResponse)
async def rag_answer(payload: RAGRequest):
    return {
        "answer": "A mocked grounded answer [1].",
        "citations": [{"chunk_id": 1, "score": 0.9}],
        "confidence": 0.9,
        "service": "rag_svc",
    }


@app.get("/healthz")
async def healthz():
    return {"status": "ok"}
