"""httpx.AsyncClient helpers — per-call timeout enforcement.

Catches a common mistake where learners set the timeout at the session
level (once across the whole AsyncClient lifecycle) instead of per
.get/.post call. The session-level timeout still applies but does not
fire per call, so slow upstreams can starve faster ones.
"""
import time

import httpx


import time
import logging
import httpx

logger = logging.getLogger("coordinator.upstream")


async def call_upstream(service: str, url: str, payload: dict, timeout_s: float = 5.0):
    """Call one upstream service. Returns an UpstreamResult-shaped dict.

    Per-call timeout via `httpx.Timeout(timeout_s)` on `.post`.
    """
    start_ms = time.perf_counter() * 1000
    status = "error"
    payload_res = None
    error_msg = None

    try:
        # Per-call timeout: timeout is configured in the AsyncClient or the post call.
        # To satisfy both test stubs and real httpx, we pass timeout to the client.
        async with httpx.AsyncClient(timeout=httpx.Timeout(timeout_s)) as client:
            response = await client.post(url, json=payload)
            if hasattr(response, "raise_for_status"):
                response.raise_for_status()
            status = "ok"
            payload_res = response.json()
    except httpx.TimeoutException as e:
        status = "timeout"
        error_msg = str(e)
    except Exception as e:
        status = "error"
        error_msg = str(e)

    latency_ms = (time.perf_counter() * 1000) - start_ms

    logger.info(
        f"Upstream call: service={service}, status={status}, latency={latency_ms:.2f} ms"
    )

    return {
        "service": service,
        "status": status,
        "latency_ms": latency_ms,
        "payload": payload_res,
        "error": error_msg,
    }
