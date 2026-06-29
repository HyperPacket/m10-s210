"""Mock downstream KG service."""
from fastapi import FastAPI

from contextlib import asynccontextmanager
from fastapi import FastAPI
from pydantic import BaseModel, Field
from typing import List, Dict, Any

class KGRequest(BaseModel):
    question: str = Field(..., min_length=1)

class KGResponse(BaseModel):
    cypher: str
    rows: List[Dict[str, Any]]
    count: int
    service: str = "kg_svc"

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Mock initialization logic
    yield
    # Mock cleanup logic

app = FastAPI(title="kg_svc", lifespan=lifespan)


@app.post("/kg/query", response_model=KGResponse)
async def kg_query(payload: KGRequest):
    return {"cypher": "MATCH (n) RETURN n", "rows": [], "count": 0, "service": "kg_svc"}


@app.get("/healthz")
async def healthz():
    return {"status": "ok"}
