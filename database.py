import os
from threading import Lock

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import declarative_base, sessionmaker

Base = declarative_base()
_session_factory = None
_init_lock = Lock()


def _get_session_factory():
    global _session_factory
    with _init_lock:
        if _session_factory is not None:
            return _session_factory

        database_url = os.getenv("DATABASE_URL")
        if not database_url and os.getenv("VERCEL"):
            raise HTTPException(503, "Set DATABASE_URL in Vercel to enable database access.")

        url = make_url(database_url or "sqlite:///./app.db")
        if url.drivername in {"postgres", "postgresql"}:
            url = url.set(drivername="postgresql+psycopg")

        connect_args = {"check_same_thread": False} if url.get_backend_name() == "sqlite" else {}
        engine = create_engine(url, connect_args=connect_args, pool_pre_ping=True)
        try:
            Base.metadata.create_all(bind=engine)
        except SQLAlchemyError:
            engine.dispose()
            raise
        _session_factory = sessionmaker(bind=engine)
        return _session_factory


def get_db():
    try:
        factory = _get_session_factory()
        with factory() as session:
            yield session
    except (SQLAlchemyError, ValueError, ImportError) as exc:
        raise HTTPException(503, "Database unavailable. Check DATABASE_URL and database access.") from exc
