"""SQLAlchemy engine, session factory and tables."""
from __future__ import annotations

from datetime import date, datetime
from typing import Iterator

from sqlalchemy import Date, DateTime, Float, Integer, String, Text, UniqueConstraint, create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from .config import database_url


class Base(DeclarativeBase):
    pass


class ApiCache(Base):
    """Raw JSON responses from Codeforces, keyed by endpoint + params."""

    __tablename__ = "api_cache"
    key: Mapped[str] = mapped_column(String(300), primary_key=True)
    payload: Mapped[str] = mapped_column(Text)
    fetched_at: Mapped[datetime] = mapped_column(DateTime)


class CsesSolved(Base):
    __tablename__ = "cses_solved"
    __table_args__ = (UniqueConstraint("handle", "problem_id"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    handle: Mapped[str] = mapped_column(String(64), index=True)
    problem_id: Mapped[str] = mapped_column(String(16))
    solved_at: Mapped[datetime] = mapped_column(DateTime)
    origin: Mapped[str] = mapped_column(String(16), default="manual")  # manual | import


class Skip(Base):
    __tablename__ = "skips"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    handle: Mapped[str] = mapped_column(String(64), index=True)
    source: Mapped[str] = mapped_column(String(16))
    problem_id: Mapped[str] = mapped_column(String(32))
    skipped_at: Mapped[datetime] = mapped_column(DateTime)


class DailySet(Base):
    """Today's 5 problems. payload = JSON list of slots {kind, source, problem_id}."""

    __tablename__ = "daily_sets"
    handle: Mapped[str] = mapped_column(String(64), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    payload: Mapped[str] = mapped_column(Text)
    shown: Mapped[str] = mapped_column(Text, default="[]")  # every problem key shown that day


class TagSnapshot(Base):
    __tablename__ = "tag_snapshots"
    handle: Mapped[str] = mapped_column(String(64), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    tag: Mapped[str] = mapped_column(String(64), primary_key=True)
    weakness: Mapped[float] = mapped_column(Float)
    solved: Mapped[int] = mapped_column(Integer)


_engine: Engine | None = None
_SessionLocal: sessionmaker[Session] | None = None


def init_engine(url: str | None = None) -> Engine:
    global _engine, _SessionLocal
    url = url or database_url()
    if url.startswith("sqlite"):
        _engine = create_engine(url, connect_args={"check_same_thread": False})
    else:
        _engine = create_engine(url, pool_pre_ping=True, pool_recycle=300)
    Base.metadata.create_all(_engine)
    _SessionLocal = sessionmaker(bind=_engine, expire_on_commit=False)
    return _engine


def get_session() -> Iterator[Session]:
    if _SessionLocal is None:
        init_engine()
    assert _SessionLocal is not None
    session = _SessionLocal()
    try:
        yield session
    finally:
        session.close()


def new_session() -> Session:
    if _SessionLocal is None:
        init_engine()
    assert _SessionLocal is not None
    return _SessionLocal()


class Note(Base):
    """A free-text note a user keeps on a problem."""

    __tablename__ = "notes"
    handle: Mapped[str] = mapped_column(String(64), primary_key=True)
    source: Mapped[str] = mapped_column(String(16), primary_key=True)
    problem_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    title: Mapped[str] = mapped_column(String(300), default="")
    url: Mapped[str] = mapped_column(String(300), default="")
    text: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime)


class ReviewCard(Base):
    """Spaced-repetition card: re-solve a problem on a growing schedule."""

    __tablename__ = "review_cards"
    handle: Mapped[str] = mapped_column(String(64), primary_key=True)
    source: Mapped[str] = mapped_column(String(16), primary_key=True)
    problem_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    title: Mapped[str] = mapped_column(String(300), default="")
    url: Mapped[str] = mapped_column(String(300), default="")
    rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tags: Mapped[str] = mapped_column(Text, default="[]")
    ease: Mapped[float] = mapped_column(Float, default=2.5)
    interval_days: Mapped[int] = mapped_column(Integer, default=1)
    reps: Mapped[int] = mapped_column(Integer, default=0)
    lapses: Mapped[int] = mapped_column(Integer, default=0)
    due: Mapped[date] = mapped_column(Date)
    last_reviewed: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime)


class ContestReminder(Base):
    __tablename__ = "contest_reminders"
    handle: Mapped[str] = mapped_column(String(64), primary_key=True)
    contest_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    minutes_before: Mapped[int] = mapped_column(Integer, default=60)
    created_at: Mapped[datetime] = mapped_column(DateTime)


class Goal(Base):
    __tablename__ = "goals"
    handle: Mapped[str] = mapped_column(String(64), primary_key=True)
    target_rating: Mapped[int] = mapped_column(Integer)
    updated_at: Mapped[datetime] = mapped_column(DateTime)
