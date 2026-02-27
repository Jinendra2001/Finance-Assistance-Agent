from fastapi import FastAPI, File, UploadFile, Form, HTTPException
from fastapi.responses import JSONResponse
import os
import uuid

from redis import Redis
from rq import Queue
from rq.job import Job, NoSuchJobError

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
JOB_TIMEOUT = 600  # 10 minutes — CrewAI pipelines with 4 agents are slow

redis_conn = Redis.from_url(REDIS_URL)
task_queue = Queue("financial_analysis", connection=redis_conn, default_timeout=JOB_TIMEOUT)

app = FastAPI(title="Financial Document Analyzer")


@app.get("/")
async def root():
    return {"message": "Financial Document Analyzer API is running"}


@app.post("/analyze", status_code=202)
async def analyze_document_endpoint(
    file: UploadFile = File(...),
    query: str = Form(default="Analyze this financial document for investment insights"),
):
    """Accept a financial document for analysis. Returns a job ID to poll for results."""
    file_id = str(uuid.uuid4())
    file_path = f"data/financial_document_{file_id}.pdf"

    os.makedirs("data", exist_ok=True)

    with open(file_path, "wb") as f:
        content = await file.read()
        f.write(content)

    if not query:
        query = "Analyze this financial document for investment insights"

    job = task_queue.enqueue(
        "worker.run_crew_job",
        query=query.strip(),
        file_path=file_path,
        job_timeout=JOB_TIMEOUT,
        meta={"filename": file.filename, "query": query},
    )

    return {
        "job_id": job.id,
        "status": "queued",
        "message": "Analysis job submitted. Poll GET /analyze/{job_id} for results.",
    }


@app.get("/analyze/{job_id}")
async def get_analysis_result(job_id: str):
    """Poll for the result of a previously submitted analysis job."""
    try:
        job = Job.fetch(job_id, connection=redis_conn)
    except NoSuchJobError:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    status = job.get_status()
    response: dict = {
        "job_id": job_id,
        "status": status,
    }

    if status == "finished":
        result = job.result
        response.update({
            "query": job.meta.get("query"),
            "analysis": result.get("analysis") if isinstance(result, dict) else str(result),
            "file_processed": job.meta.get("filename"),
        })
    elif status == "failed":
        response["error"] = str(job.exc_info)

    return response


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)