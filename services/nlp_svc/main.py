"""Mock downstream NLP service.

In the live stretch repo, this is replaced with the decomposed nlp_svc
that wraps the Lab's /extract endpoint. Here it ships as a minimal mock
the coordinator can fan out against while the learner authors the real
service body.
"""
from fastapi import FastAPI

from contextlib import asynccontextmanager
from fastapi import FastAPI
from pydantic import BaseModel, Field
from typing import List, Dict, Any

class ExtractRequest(BaseModel):
    question: str = Field(..., min_length=1)

class ExtractResponse(BaseModel):
    entities: List[Dict[str, Any]]
    service: str = "nlp_svc"

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Mock initialization logic
    yield
    # Mock cleanup logic

app = FastAPI(title="nlp_svc", lifespan=lifespan)


@app.post("/extract", response_model=ExtractResponse)
async def extract(payload: ExtractRequest):
    return {"entities": [], "service": "nlp_svc"}


@app.get("/healthz")
async def healthz():
    return {"status": "ok"}
