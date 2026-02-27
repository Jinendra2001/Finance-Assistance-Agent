# Financial Document Analyzer

## Project Overview

A financial document analysis system that processes corporate reports, financial statements, and investment documents using AI-powered CrewAI agents. Requests are processed asynchronously via an RQ (Redis Queue) worker so the API can handle concurrent submissions.

## Getting Started

### 1. Install Python Dependencies

```sh
pip install -r requirements.txt
```

### 2. Start Redis

Redis is required as the job queue backend. Start it with Docker Compose:

```sh
docker compose up -d
```

This starts:
- **Redis** on `localhost:6379`
- **RQ Dashboard** on `http://localhost:9181` (optional monitoring UI)

### 3. Start the RQ Worker

In a separate terminal, start the background worker that processes analysis jobs:

```sh
python worker.py
```

### 4. Start the API Server

```sh
python main.py
```

The API runs at `http://localhost:8000`.

### 5. Sample Document

Download a financial PDF for testing (e.g., Tesla Q2 2025):

```sh
mkdir -p data
curl -o data/sample.pdf https://www.tesla.com/sites/default/files/downloads/TSLA-Q2-2025-Update.pdf
```

## API Usage

### Submit a document for analysis

```sh
curl -X POST http://localhost:8000/analyze \
  -F "file=@data/sample.pdf" \
  -F "query=Analyze this financial document for investment insights"
```

Response (202 Accepted):

```json
{
  "job_id": "abc-123",
  "status": "queued",
  "message": "Analysis job submitted. Poll GET /analyze/{job_id} for results."
}
```

### Poll for results

```sh
curl http://localhost:8000/analyze/{job_id}
```

Possible statuses: `queued`, `started`, `finished`, `failed`.

When `finished`, the response includes the full analysis.

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `OPENAI_API_KEY` | (required) | OpenAI API key for GPT-4 |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection URL |

## Features

- Upload financial documents (PDF format)
- Async job queue for concurrent request handling
- AI-powered financial analysis (4-agent CrewAI pipeline)
- Investment recommendations
- Risk assessment
- Job monitoring via RQ Dashboard
