import os
from pathlib import Path
from urllib.parse import quote_plus

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")


def build_database_url() -> str:

    database_url = os.getenv("DATABASE_URL")

    if database_url:
        return database_url

    return "mysql+pymysql://root:root%4039@localhost/ai_rca_v2"


DATABASE_URL = build_database_url()

engine_kwargs = {
    "pool_pre_ping": True
}

engine = create_engine(
    DATABASE_URL,
    **engine_kwargs
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

Base = declarative_base()


def init_db():

    from db_models import (
        Incident,
        Log,
        Recommendation,
        Report
    )

    Base.metadata.create_all(
        bind=engine
    )


def get_db():

    db = SessionLocal()

    try:
        yield db

    finally:
        db.close()