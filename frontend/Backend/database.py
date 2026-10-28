from sqlalchemy import create_engine

DATABASE_URL = "sqlite:///./logs.db"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}
)