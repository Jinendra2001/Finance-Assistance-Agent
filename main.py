from fastapi import FastAPI, File, UploadFile, Form, HTTPException, Query
import os
import uuid
from typing import Optional

from redis import Redis
from rq import Queue as RQQueue
from rq.job import Job, NoSuchJobError
from sqlalchemy.orm import Session

from db import init_db, get_db, save_record, AnalysisRecord, JobStatus, SessionLocal

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
JOB_TIMEOUT = 600

redis_conn = Redis.from_url(REDIS_URL)
task_queue = RQQueue("financial_analysis", connection=redis_conn, default_timeout=JOB_TIMEOUT)

app = FastAPI(title="Financial Document Analyzer")


@app.on_event("startup")
def on_startup():
    init_db()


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

    save_record(AnalysisRecord(
        job_id=job.id,
        filename=file.filename,
        query=query.strip(),
        status=JobStatus.QUEUED,
    ))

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


@app.get("/history")
async def list_analysis_history(
    status: Optional[str] = Query(None, description="Filter by status (queued, started, finished, failed)"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    """List past analysis jobs stored in the database."""
    with SessionLocal() as db:
        q = db.query(AnalysisRecord).order_by(AnalysisRecord.created_at.desc())
        if status:
            q = q.filter(AnalysisRecord.status == status)
        records = q.offset(offset).limit(limit).all()

    return [
        {
            "job_id": r.job_id,
            "filename": r.filename,
            "query": r.query,
            "status": r.status.value if r.status else None,
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "finished_at": r.finished_at.isoformat() if r.finished_at else None,
        }
        for r in records
    ]


@app.get("/history/{job_id}")
async def get_analysis_history_detail(job_id: str):
    """Get the full stored result of a past analysis job."""
    with SessionLocal() as db:
        record = db.query(AnalysisRecord).filter(AnalysisRecord.job_id == job_id).first()

    if not record:
        raise HTTPException(status_code=404, detail=f"No record found for job {job_id}")

    return {
        "job_id": record.job_id,
        "filename": record.filename,
        "query": record.query,
        "status": record.status.value if record.status else None,
        "analysis": record.analysis,
        "error": record.error,
        "created_at": record.created_at.isoformat() if record.created_at else None,
        "finished_at": record.finished_at.isoformat() if record.finished_at else None,
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)