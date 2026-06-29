"""Multi-service coordinator — Stretch Thu (Honors Track).

The coordinator exposes a single POST /answer endpoint. On each call it:
1. Calls the classifier service to identify which downstream service(s)
   should answer the question.
2. Fans out to the selected service(s) via httpx.AsyncClient with a
   per-call 5-second timeout.
3. Aggregates the responses and returns a single AnswerResponse.
4. If any upstream returns a 5xx or times out, the coordinator returns
   200 with `partial: true` and a per-service attribution payload —
   never a 5xx that would lose the working upstream's response.
"""
import os
import time
import json
import logging
import asyncio
from fastapi import FastAPI, HTTPException
import httpx

try:
    from .models import AnswerRequest, AnswerResponse
    from .upstream import call_upstream
except (ImportError, ValueError):
    from models import AnswerRequest, AnswerResponse
    from upstream import call_upstream

# Set up structured request logging
logger = logging.getLogger("coordinator.main")
logging.basicConfig(level=logging.INFO, format="%(message)s")

app = FastAPI(title="Stretch Thu — Multi-Service Coordinator")

CLASSIFIER_URL = os.getenv("CLASSIFIER_URL", "http://classifier_svc:8000/classify")
SERVICE_URLS = {
    "nlp_svc": os.getenv("NLP_URL", "http://nlp_svc:8000/extract"),
    "kg_svc": os.getenv("KG_URL", "http://kg_svc:8000/kg/query"),
    "rag_svc": os.getenv("RAG_URL", "http://rag_svc:8000/rag/answer"),
}


@app.post("/answer", response_model=AnswerResponse)
async def answer(req: AnswerRequest):
    """Classify → fan out → aggregate → respond.

    Returns AnswerResponse. `partial: true` iff one or more upstreams
    failed or timed out.
    """
    start_time = time.perf_counter()
    
    # 1. Ask the classifier which downstream services should answer
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            clf_res = await client.post(CLASSIFIER_URL, json={"question": req.question})
            clf_res.raise_for_status()
            routes = clf_res.json().get("routes", [])
    except Exception as e:
        logger.error(f"Classifier call failed: {e}")
        # If classifier itself fails, we cannot proceed, so return 503
        raise HTTPException(
            status_code=503,
            detail={
                "error": "Classifier service unavailable",
                "message": str(e)
            }
        )

    # Filter for valid routes that we have endpoints configured for
    services_to_call = [r["service"] for r in routes if r.get("service") in SERVICE_URLS]
    
    if not services_to_call:
        raise HTTPException(
            status_code=503,
            detail={
                "error": "No valid downstream service routes found.",
                "results": {},
                "partial": False,
                "responded": []
            }
        )

    # 2. Fan out concurrent call_upstream tasks
    tasks = []
    for svc in services_to_call:
        url = SERVICE_URLS[svc]
        timeout_s = 10.0 if svc == "rag_svc" else 5.0
        tasks.append(call_upstream(svc, url, {"question": req.question}, timeout_s=timeout_s))

    upstream_results = await asyncio.gather(*tasks)

    # 3. Aggregate results
    results = {}
    responded = []
    for res in upstream_results:
        svc_name = res["service"]
        status = res["status"]
        if status == "ok":
            # Extract payload or result to match stub return keys
            payload = res.get("payload") if "payload" in res else res.get("result")
            results[svc_name] = payload
            responded.append(svc_name)
        else:
            results[svc_name] = None

    # Determine status/partial flag
    total_requested = len(services_to_call)
    successful_calls = len(responded)
    
    partial = False
    if 0 < successful_calls < total_requested:
        partial = True
    elif successful_calls == 0:
        # All upstreams failed -> return 503
        raise HTTPException(
            status_code=503,
            detail={
                "error": "All upstreams failed or timed out",
                "results": results,
                "partial": False,
                "responded": responded
            }
        )

    total_latency_ms = (time.perf_counter() - start_time) * 1000

    # 4. Structured request logging
    log_payload = {
        "event": "inbound_request",
        "question": req.question,
        "upstreams_called": services_to_call,
        "upstreams_responded": responded,
        "latency_ms": round(total_latency_ms, 2),
        "partial": partial
    }
    logger.info(json.dumps(log_payload))

    return AnswerResponse(
        results=results,
        partial=partial,
        responded=responded
    )


@app.get("/healthz")
async def healthz():
    return {"status": "ok"}
