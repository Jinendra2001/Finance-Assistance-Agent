import os
from datetime import datetime, timezone

from sqlalchemy import create_engine, Column, String, Text, DateTime, Enum as SAEnum
from sqlalchemy.orm import declarative_base, sessionmaker, Session
import enum

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///data/analysis.db")

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
Base = declarative_base()


class JobStatus(str, enum.Enum):
    QUEUED = "queued"
    STARTED = "started"
    FINISHED = "finished"
    FAILED = "failed"


class AnalysisRecord(Base):
    __tablename__ = "analysis_records"

    job_id = Column(String, primary_key=True, index=True)
    filename = Column(String, nullable=True)
    query = Column(Text, nullable=False)
    status = Column(SAEnum(JobStatus), nullable=False, default=JobStatus.QUEUED)
    analysis = Column(Text, nullable=True)
    error = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    finished_at = Column(DateTime, nullable=True)


def init_db():
    os.makedirs("data", exist_ok=True)
    Base.metadata.create_all(bind=engine)


def get_db() -> Session:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def save_record(record: AnalysisRecord):
    with SessionLocal() as session:
        merged = session.merge(record)
        session.commit()
        session.refresh(merged)
        return merged
