import os
from datetime import datetime, timezone

from redis import Redis
from rq import Worker, Queue, get_current_job

from crewai import Crew, Process
from agents import financial_analyst, verifier, investment_advisor, risk_assessor
from task import verification, analyze_financial_document, investment_analysis, risk_assessment
from db import init_db, save_record, AnalysisRecord, JobStatus

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

init_db()


def run_crew_job(query: str, file_path: str) -> dict:
    """Execute the full CrewAI pipeline as a background job."""
    job = get_current_job()
    job_id = job.id if job else "unknown"
    filename = job.meta.get("filename") if job else None

    record = AnalysisRecord(
        job_id=job_id,
        filename=filename,
        query=query,
        status=JobStatus.STARTED,
    )
    save_record(record)

    try:
        financial_crew = Crew(
            agents=[verifier, financial_analyst, investment_advisor, risk_assessor],
            tasks=[
                verification,
                analyze_financial_document,
                investment_analysis,
                risk_assessment,
            ],
            process=Process.sequential,
            verbose=True,
        )
        result = financial_crew.kickoff({"query": query})
        analysis_text = str(result)

        record.status = JobStatus.FINISHED
        record.analysis = analysis_text
        record.finished_at = datetime.now(timezone.utc)
        save_record(record)

        return {"status": "success", "analysis": analysis_text}

    except Exception as exc:
        record.status = JobStatus.FAILED
        record.error = str(exc)
        record.finished_at = datetime.now(timezone.utc)
        save_record(record)
        raise

    finally:
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except OSError:
                pass


if __name__ == "__main__":
    redis_conn = Redis.from_url(REDIS_URL)
    queues = [Queue("financial_analysis", connection=redis_conn)]
    worker = Worker(queues, connection=redis_conn)
    print(f"Starting RQ worker, listening on queues: {[q.name for q in queues]}")
    worker.work(with_scheduler=True)
