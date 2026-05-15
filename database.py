from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from config import get_settings


settings = get_settings()
connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}

engine = create_engine(settings.database_url, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def init_db() -> None:
    import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    ensure_sqlite_schema()


def ensure_sqlite_schema() -> None:
    if not settings.database_url.startswith("sqlite"):
        return

    existing = {column["name"] for column in inspect(engine).get_columns("leads")}
    columns = {
        "property_type": "VARCHAR(60)",
        "timeline": "VARCHAR(80)",
        "stage": "VARCHAR(40) DEFAULT 'new'",
        "qualification_score": "INTEGER DEFAULT 35",
        "min_budget_lakh": "FLOAT",
        "max_budget_lakh": "FLOAT",
        "last_ai_reply": "TEXT",
        "next_follow_up_at": "DATETIME",
    }
    with engine.begin() as connection:
        for name, definition in columns.items():
            if name not in existing:
                connection.execute(text(f"ALTER TABLE leads ADD COLUMN {name} {definition}"))
        connection.execute(text("UPDATE leads SET lead_score = 'High' WHERE qualification_score >= 80"))
        connection.execute(text("UPDATE leads SET lead_score = 'Medium' WHERE qualification_score >= 55 AND qualification_score < 80"))
        connection.execute(text("UPDATE leads SET lead_score = 'Low' WHERE qualification_score < 55"))


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
