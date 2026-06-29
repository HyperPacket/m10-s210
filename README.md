# Stretch Thu — Multi-Service Coordinator (Honors Track)

> Honors Track — for learners who have completed all core Module 10
> assignments, are On Track or Advanced, and are attending consistently.

Decompose the Module 10 Lab's monolithic backend into three downstream
microservices (NLP, KG, RAG), add a query-classifier service, and add
a coordinator service that fans out to the selected downstream(s) and
handles partial failure gracefully.

> Read the full spec on the cohort site:
> <https://LevelUp-Applied-AI.github.io/aispire-14005-pages/modules/module-10/14bc816e>

# Multi-Service Coordinator Stack (Stretch Honors)

Decompose the monolithic backend into three downstream microservices (`nlp_svc`, `kg_svc`, `rag_svc`), a query-classifier service (`classifier_svc`), and a coordinator orchestration layer (`coordinator`) that fans out requests to the selected downstreams and handles partial failure gracefully.

---

## Architecture & Coordinator Design

The architecture implements a coordinator-worker topology designed to process search intents and recipes requests:

1. **Classification**: The inbound query hits the coordinator `/answer` endpoint. The coordinator first calls the rules-based classifier (`classifier_svc`) to identify which downstream microservices can answer the question based on token overlap heuristics.
2. **Fan-out**: The coordinator processes the classifier's routing table and invokes the required backends (`nlp_svc`, `kg_svc`, and `rag_svc`) concurrently using python's `asyncio.gather`.
3. **Graceful Degradation / Error Handling**:
   - **Per-Call Timeout**: The coordinator enforces a timeout per upstream request (5.0s default, 10.0s for `rag_svc`) via `httpx.Timeout`.
   - **Partial Failure**: If one upstream fails or times out, the coordinator aggregates successful ones, sets `"partial": true`, and returns an HTTP 200 with the successful payloads and a list of which upstreams responded.
   - **Total Failure**: If all upstreams fail, the coordinator returns an HTTP 503 Service Unavailable with a structured JSON detail of the failures.

### Microservice Split: Cost / Benefit Analysis

* **Benefits**: 
  - **Scale Independence**: Resource-heavy services like RAG (which typically loads large language models) can be scaled independently of fast, cheap services like NLP extraction and Graph queries.
  - **Fault Isolation**: Outages in the RAG generation pipeline do not bring down entity extraction or Cypher graph queries. The coordinator can still degrade gracefully and serve partial responses.
  - **Technology Flexibility**: Different teams can work on different services using the best stack for the job (e.g., using PyTorch for the classifier and Neo4j drivers for the KG).
* **Costs**:
  - **Latency Overhead**: Calling services over HTTP introduces serialization/deserialization cost and network latency.
  - **Operational Complexity**: Maintaining 5 distinct Dockerfiles, health checks, dependency chains, and service-to-service connection configurations increases configuration overhead.
  - **Data Duplication / Shared Concerns**: Duplicating shared logic, common Pydantic models, custom exception classes, and logging setups violates DRY (Don't Repeat Yourself) principles across codebase boundaries.

---

## Runbook

### Prerequisites
* Docker and Docker Compose
* Python 3.11+ (for local unit testing)

### 1. Build and Run the Stack
To build and start the 5-service microservices stack:
```bash
docker compose up --build -d
```

Confirm that all services are healthy and running:
```bash
docker compose ps
```

### 2. Manual Verification

#### Happy Paths (Success)
* **KG Query Routing**:
  ```bash
  curl -s -X POST http://localhost:8000/answer -H "Content-Type: application/json" -d '{"question": "find Sichuan recipes"}' | json_pp
  ```
  *Response (200 OK)*: Calls `kg_svc` only. `"partial": false`, `"responded": ["kg_svc"]`.

* **RAG Query Routing**:
  ```bash
  curl -s -X POST http://localhost:8000/answer -H "Content-Type: application/json" -d '{"question": "how to make ginger tea"}' | json_pp
  ```
  *Response (200 OK)*: Calls `rag_svc` only. `"partial": false`, `"responded": ["rag_svc"]`.

* **Hybrid Query Routing**:
  ```bash
  curl -s -X POST http://localhost:8000/answer -H "Content-Type: application/json" -d '{"question": "find recipes and how to prep ginger"}' | json_pp
  ```
  *Response (200 OK)*: Calls both `kg_svc` and `rag_svc`. `"partial": false`, `"responded": ["kg_svc", "rag_svc"]`.

#### Partial Failure Path
1. Stop the `rag_svc` container:
   ```bash
   docker compose stop rag_svc
   ```
2. Re-run the Hybrid query:
   ```bash
   curl -s -X POST http://localhost:8000/answer -H "Content-Type: application/json" -d '{"question": "find recipes and how to prep ginger"}' | json_pp
   ```
   *Response (200 OK)*: Returns `"partial": true`, `"responded": ["kg_svc"]`. The `rag_svc` payload will be `null`.

#### Total Failure Path
1. Stop the remaining backends:
   ```bash
   docker compose stop kg_svc nlp_svc
   ```
2. Run the Hybrid query:
   ```bash
   curl -i -s -X POST http://localhost:8000/answer -H "Content-Type: application/json" -d '{"question": "find recipes and how to prep ginger"}'
   ```
   *Response (503 Service Unavailable)*:
   ```json
   {"detail":{"error":"All upstreams failed or timed out","results":{"kg_svc":null,"rag_svc":null},"partial":false,"responded":[]}}
   ```

3. Clean up the stack:
   ```bash
   docker compose down
   ```

---

## Observability & Logging

The coordinator produces structured request logs:
- **Upstream Call Log**: Emitted on every upstream call (success, timeout, or error) to capture service name, call status, and call latency.
  ```
  Upstream call: service=kg_svc, status=ok, latency=64.46 ms
  Upstream call: service=rag_svc, status=error, latency=39.35 ms
  ```
- **Inbound Request Log**: Emitted as a single structured JSON line per request to detail which services were called, which responded, the total latency, and the partial flag.
  ```json
  {"event": "inbound_request", "question": "find recipes and how to prep ginger", "upstreams_called": ["kg_svc", "rag_svc"], "upstreams_responded": ["kg_svc"], "latency_ms": 92.76, "partial": true}
  ```

---

## Testing

CI runs unit-style tests against httpx mocks. To run them locally:
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest
```

## License

This repository is provided for educational use only. See [LICENSE](LICENSE) for terms.
