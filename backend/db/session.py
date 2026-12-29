from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from backend.config import Settings
from backend.db.models import AppSettings, Base


def create_session_factory(settings: Settings) -> sessionmaker[Session]:
    database_url = make_url(settings.database_url)
    if (
        database_url.get_backend_name() == "sqlite"
        and database_url.database
        and database_url.database != ":memory:"
    ):
        Path(database_url.database).expanduser().parent.mkdir(
            parents=True,
            exist_ok=True,
        )
    connect_args = (
        {"check_same_thread": False}
        if settings.database_url.startswith("sqlite")
        else {}
    )
    engine = create_engine(settings.database_url, connect_args=connect_args)
    Base.metadata.create_all(engine)
    return sessionmaker(autocommit=False, autoflush=False, bind=engine)


SessionLocal: sessionmaker[Session] | None = None


def configure_database(settings: Settings) -> None:
    global SessionLocal
    SessionLocal = create_session_factory(settings)
    with SessionLocal() as database:
        if database.get(AppSettings, 1) is None:
            provider = "gapgpt"
            base_url = "https://api.gapgpt.ir/v1"
            model = "gpt-4o"
            if "llm_base_url" in settings.model_fields_set:
                base_url = str(settings.llm_base_url).rstrip("/")
                provider = (
                    "openai"
                    if str(settings.llm_base_url).rstrip("/").startswith(
                        "https://api.openai.com"
                    )
                    else "gapgpt"
                )
            if "llm_model" in settings.model_fields_set:
                model = settings.llm_model
            database.add(
                AppSettings(
                    id=1,
                    llm_provider=provider,
                    llm_api_key="",
                    llm_model=model,
                    llm_base_url=base_url,
                )
            )
            database.commit()


def get_db() -> Generator[Session, None, None]:
    if SessionLocal is None:
        raise RuntimeError("Database is not configured")
    database = SessionLocal()
    try:
        yield database
    finally:
        database.close()

