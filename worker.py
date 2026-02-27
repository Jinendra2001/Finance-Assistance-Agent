import os
from redis import Redis
from rq import Worker, Queue

from crewai import Crew, Process
from agents import financial_analyst, verifier, investment_advisor, risk_assessor
from task import verification, analyze_financial_document, investment_analysis, risk_assessment

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")


def run_crew_job(query: str, file_path: str) -> dict:
    """Execute the full CrewAI pipeline as a background job."""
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
        return {"status": "success", "analysis": str(result)}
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
