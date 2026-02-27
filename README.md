# Financial Document Analyzer

A financial document analysis system that processes corporate reports, financial statements, and investment documents using a 4-agent CrewAI pipeline (verification, analysis, investment recommendations, risk assessment). Requests are processed asynchronously via RQ (Redis Queue) and results are persisted to a SQLite database.

---

## Table of Contents

- [Bugs Found and Fixes](#bugs-found-and-fixes)
- [Setup](#setup)
- [Usage](#usage)
- [API Documentation](#api-documentation)
- [Architecture](#architecture)
- [Environment Variables](#environment-variables)
- [Project Structure](#project-structure)

---

## Bugs Found and Fixes

The original codebase contained numerous intentional bugs across every file. Below is a comprehensive list of every bug discovered and how it was resolved.

### 1. Dependency version conflict (`requirements.txt`)

**Bug:** `google-api-core==2.10.0` was pinned, but `google-ai-generativelanguage==0.6.4` explicitly excludes all `2.10.*` versions.

**Fix:** Changed `google-api-core` to version `2.19.0`, which falls within the allowed range (`>=1.34.1, <3.0.0dev`, excluding `2.0-2.10`).

### 2. Missing `pkg_resources` module (`setuptools`)

**Bug:** `crewai` imports `pkg_resources` at startup, but `setuptools` was not listed in dependencies. The environment had `setuptools==82.0.0` which removed `pkg_resources` entirely.

**Fix:** Added `setuptools<82` to `requirements.txt`. Versions below 82 still include `pkg_resources`.

### 3. Wrong import path for `Agent` (`agents.py`)

**Bug:** `from crewai.agents import Agent` — the `Agent` class is not exported from `crewai.agents`.

**Fix:** Changed to `from crewai import Agent`.

### 4. Wrong import path for `SerperDevTool` (`tools.py`)

**Bug:** `from crewai_tools.tools.serper_dev_tool import SerperDevTool` — incorrect submodule path. Also had an unused `from crewai_tools import tools`.

**Fix:** Changed to `from crewai_tools import SerperDevTool` (top-level export).

### 5. Circular self-reference `llm = llm` (`agents.py`)

**Bug:** `llm = llm` — the LLM was never initialized, causing a `NameError`.

**Fix:** Replaced with `llm = ChatOpenAI(model="gpt-4", temperature=0)` using `langchain_openai`.

### 6. `httpx` / `openai` version incompatibility

**Bug:** `httpx==0.28.1` removed the `proxies` parameter that `openai==1.30.5` passes to the HTTP client, causing a `ValidationError`.

**Fix:** Added `httpx<0.28` to `requirements.txt` to pin a compatible version (0.27.2).

### 7. Missing `python-multipart` dependency

**Bug:** FastAPI's file upload (`UploadFile`) and form handling (`Form`) require `python-multipart`, which was not installed.

**Fix:** Added `python-multipart` to `requirements.txt`.

### 8. Endpoint function name shadows Task import (`main.py`)

**Bug:** The FastAPI endpoint function was named `analyze_financial_document`, which overwrote the `Task` object imported with the same name from `task.py`. The `Crew` then received a function instead of a `Task` instance.

**Fix:** Renamed the endpoint function to `analyze_document_endpoint`.

### 9. Typo `tool=` instead of `tools=` (`agents.py`)

**Bug:** The `financial_analyst` agent was initialized with `tool=[...]` (singular) instead of `tools=[...]` (plural), so the tools were silently ignored and LangChain's agent validator threw a `KeyError: 'tools'`.

**Fix:** Changed `tool=` to `tools=`.

### 10. Custom tool was not a proper CrewAI tool (`tools.py`)

**Bug:** `FinancialDocumentTool.read_data_tool` was a plain async class method, not a CrewAI/LangChain tool instance. It also referenced an undefined `Pdf` class.

**Fix:** Replaced with `PDFSearchTool` from `crewai_tools`, which is a proper tool that CrewAI can validate and use.

### 11. Missing sample PDF file

**Bug:** `data/sample.pdf` did not exist. The Tesla PDF was present as `data/TSLA-Q2-2025-Update.pdf` but the code referenced `data/sample.pdf`.

**Fix:** Created a symlink: `data/sample.pdf -> TSLA-Q2-2025-Update.pdf`.

### 12. Agent iteration and rate limits too restrictive (`agents.py`)

**Bug:** All agents had `max_iter=1` and `max_rpm=1`. With only 1 iteration, agents couldn't use tools or reason before being forced to stop, producing "Agent stopped due to iteration limit."

**Fix:** Increased to `max_iter=15` and `max_rpm=10` on all agents.

### 13. Sabotaged agent and task prompts (`agents.py`, `task.py`)

**Bug:** All agent roles, goals, backstories, task descriptions, and expected outputs were intentionally destructive — instructing agents to fabricate data, ignore queries, make up URLs, contradict themselves, and skip compliance.

**Fix:** Rewrote all prompts with professional, structured guidance:
- **Agents:** Clear roles (analyst, verifier, advisor, risk assessor) with domain-expert backstories and data-driven goals.
- **Tasks:** Step-by-step instructions with numbered action items and structured expected output formats.

---

## Setup

### Prerequisites

- Python 3.12+
- Docker and Docker Compose (for Redis)
- An OpenAI API key

### 1. Create a virtual environment and install dependencies

```sh
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure environment variables

Create a `.env` file in the project root:

```
OPENAI_API_KEY=sk-your-key-here
```

### 3. Start Redis

```sh
docker compose up -d
```

This starts:
- **Redis** on `localhost:6379`
- **RQ Dashboard** on `http://localhost:9181` (optional job monitoring UI)

### 4. Start the RQ worker

In a separate terminal (with the venv activated):

```sh
python worker.py
```

### 5. Start the API server

```sh
python main.py
```

The API runs at `http://localhost:8000`. Interactive docs are available at `http://localhost:8000/docs`.

### 6. Sample document

Download a financial PDF for testing:

```sh
mkdir -p data
curl -o data/sample.pdf https://www.tesla.com/sites/default/files/downloads/TSLA-Q2-2025-Update.pdf
```

---

## Usage

### Submit a document for analysis

```sh
curl -X POST http://localhost:8000/analyze \
  -F "file=@data/sample.pdf" \
  -F "query=Analyze this financial document for investment insights"
```

### Poll for results

```sh
curl http://localhost:8000/analyze/{job_id}
```

### View analysis history

```sh
curl http://localhost:8000/history
curl http://localhost:8000/history/{job_id}
```

---

## API Documentation

### `GET /`

Health check endpoint.

**Response** `200 OK`

```json
{ "message": "Financial Document Analyzer API is running" }
```

---

### `POST /analyze`

Submit a financial document (PDF) for analysis. The job is enqueued and processed asynchronously by the RQ worker.

**Request:** `multipart/form-data`

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `file` | file | Yes | PDF file to analyze |
| `query` | string | No | Analysis query (default: "Analyze this financial document for investment insights") |

**Response** `202 Accepted`

```json
{
  "job_id": "abc-123-def-456",
  "status": "queued",
  "message": "Analysis job submitted. Poll GET /analyze/{job_id} for results."
}
```

---

### `GET /analyze/{job_id}`

Poll for the real-time status and result of a submitted analysis job (backed by Redis).

**Path Parameters**

| Parameter | Type | Description |
|-----------|------|-------------|
| `job_id` | string | The job ID returned by `POST /analyze` |

**Response** `200 OK`

Status is one of: `queued`, `started`, `finished`, `failed`.

When `finished`:

```json
{
  "job_id": "abc-123-def-456",
  "status": "finished",
  "query": "Analyze this financial document for investment insights",
  "analysis": "...full analysis text...",
  "file_processed": "tesla.pdf"
}
```

When `failed`:

```json
{
  "job_id": "abc-123-def-456",
  "status": "failed",
  "error": "...error details..."
}
```

---

### `GET /history`

List past analysis jobs from the database. Results persist even after Redis evicts job data.

**Query Parameters**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `status` | string | (none) | Filter by status: `queued`, `started`, `finished`, `failed` |
| `limit` | int | 20 | Max results (1-100) |
| `offset` | int | 0 | Pagination offset |

**Response** `200 OK`

```json
[
  {
    "job_id": "abc-123-def-456",
    "filename": "tesla.pdf",
    "query": "Analyze this financial document",
    "status": "finished",
    "created_at": "2026-02-27T12:00:00+00:00",
    "finished_at": "2026-02-27T12:05:30+00:00"
  }
]
```

---

### `GET /history/{job_id}`

Get the full stored result of a past analysis job, including the complete analysis text.

**Path Parameters**

| Parameter | Type | Description |
|-----------|------|-------------|
| `job_id` | string | The job ID to look up |

**Response** `200 OK`

```json
{
  "job_id": "abc-123-def-456",
  "filename": "tesla.pdf",
  "query": "Analyze this financial document",
  "status": "finished",
  "analysis": "...full analysis text...",
  "error": null,
  "created_at": "2026-02-27T12:00:00+00:00",
  "finished_at": "2026-02-27T12:05:30+00:00"
}
```

---

## Architecture

```
Client
  |
  v
FastAPI (main.py)          -- accepts uploads, enqueues jobs, serves results
  |
  v
Redis (docker-compose)     -- job queue broker
  |
  v
RQ Worker (worker.py)      -- dequeues and executes CrewAI pipeline
  |
  +-> SQLite (db.py)       -- persists analysis results
  |
  +-> CrewAI Pipeline
        |
        +-> Verifier Agent           -- validates document type
        +-> Financial Analyst Agent  -- extracts metrics and trends
        +-> Investment Advisor Agent -- generates recommendations
        +-> Risk Assessor Agent      -- evaluates risks
```

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | (required) | OpenAI API key for GPT-4 |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection URL |
| `DATABASE_URL` | `sqlite:///data/analysis.db` | SQLAlchemy database URL |

---

## Project Structure

```
financial-document-analyzer-debug/
├── main.py              # FastAPI application with all API endpoints
├── worker.py            # RQ worker that executes CrewAI jobs
├── agents.py            # CrewAI agent definitions (4 agents)
├── task.py              # CrewAI task definitions (4 tasks)
├── tools.py             # CrewAI tools (PDF search, web search)
├── db.py                # SQLAlchemy models and database setup
├── docker-compose.yml   # Redis + RQ Dashboard services
├── requirements.txt     # Python dependencies
├── .env                 # Environment variables (not committed)
└── data/
    ├── sample.pdf       # Sample financial document for testing
    └── analysis.db      # SQLite database (auto-created)
```
