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

    mysql_host = os.getenv("MYSQL_HOST")
    mysql_database = os.getenv("MYSQL_DATABASE") or os.getenv("MYSQL_DB")
    mysql_user = os.getenv("MYSQL_USER") or os.getenv("MYSQL_USERNAME")
    mysql_password = os.getenv("MYSQL_PASSWORD") or os.getenv("MYSQL_PASS")

    if mysql_host or mysql_database or mysql_user:
        host = mysql_host or "127.0.0.1"
        port = os.getenv("MYSQL_PORT", "3306")
        user = mysql_user or "root"
        password = mysql_password or ""
        database = mysql_database or "ai_rca"

        return (
            f"mysql+pymysql://{user}:{quote_plus(str(password))}@{host}:{port}/{database}"
            "?charset=utf8mb4"
        )

    return "sqlite:///./rca.db"


DATABASE_URL = build_database_url()


engine_kwargs = {"pool_pre_ping": True}

if DATABASE_URL.startswith("sqlite"):
    engine_kwargs["connect_args"] = {"check_same_thread": False}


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


def init_db() -> None:
    from db_models import Incident, Log, Recommendation, Report

    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()