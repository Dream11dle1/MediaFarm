"""SQLite database setup and management via SQLAlchemy."""

from __future__ import annotations

import os
from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    Integer,
    String,
    Text,
    create_engine,
)
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    pass


class TopicRow(Base):
    __tablename__ = "topics"

    id = Column(String, primary_key=True)
    title = Column(Text, nullable=False)
    niche = Column(String, nullable=False)
    source = Column(String, default="evergreen")
    used = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class VideoRow(Base):
    __tablename__ = "videos"

    id = Column(String, primary_key=True)
    topic_id = Column(String)
    script_json = Column(Text)
    voice_path = Column(String)
    video_path = Column(String)
    final_path = Column(String)
    duration = Column(Float)
    status = Column(String, default="topic_generated")
    error_message = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    published_at = Column(DateTime)


class PublicationRow(Base):
    __tablename__ = "publications"

    id = Column(String, primary_key=True)
    video_id = Column(String)
    platform = Column(String)
    platform_video_id = Column(String)
    url = Column(String)
    status = Column(String, default="pending")
    published_at = Column(DateTime)


class ExpenseRow(Base):
    __tablename__ = "expenses"

    id = Column(Integer, primary_key=True, autoincrement=True)
    service = Column(String)
    operation = Column(String)
    cost_usd = Column(Float)
    video_id = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)


class Database:
    """Thin wrapper around SQLAlchemy engine + session."""

    def __init__(self, db_path: str = "./data/content_farm.db") -> None:
        os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
        self.engine = create_engine(f"sqlite:///{db_path}", echo=False)
        Base.metadata.create_all(self.engine)
        self._session_factory = sessionmaker(bind=self.engine)

    def session(self) -> Session:
        return self._session_factory()

    # --- Topic helpers ---

    def get_used_topic_titles(self, niche: str) -> list[str]:
        with self.session() as s:
            rows = s.query(TopicRow.title).filter(
                TopicRow.niche == niche,
                TopicRow.used == True,  # noqa: E712
            ).all()
            return [r.title for r in rows]

    def save_topic(self, topic_id: str, title: str, niche: str, source: str) -> None:
        with self.session() as s:
            s.add(TopicRow(id=topic_id, title=title, niche=niche, source=source))
            s.commit()

    def mark_topic_used(self, topic_id: str) -> None:
        with self.session() as s:
            row = s.query(TopicRow).filter(TopicRow.id == topic_id).first()
            if row:
                row.used = True
                s.commit()

    # --- Video helpers ---

    def save_video(self, video_id: str, topic_id: str, status: str, **kwargs) -> None:
        with self.session() as s:
            s.add(VideoRow(id=video_id, topic_id=topic_id, status=status, **kwargs))
            s.commit()

    def update_video_status(self, video_id: str, status: str, **kwargs) -> None:
        with self.session() as s:
            row = s.query(VideoRow).filter(VideoRow.id == video_id).first()
            if row:
                row.status = status
                for k, v in kwargs.items():
                    setattr(row, k, v)
                s.commit()

    # --- Publication helpers ---

    def save_publication(
        self, pub_id: str, video_id: str, platform: str,
        platform_video_id: str = "", url: str = "", status: str = "pending",
    ) -> None:
        with self.session() as s:
            s.add(PublicationRow(
                id=pub_id, video_id=video_id, platform=platform,
                platform_video_id=platform_video_id, url=url, status=status,
                published_at=datetime.utcnow() if status == "published" else None,
            ))
            s.commit()

    # --- Expense helpers ---

    def record_expense(self, service: str, operation: str, cost_usd: float, video_id: str = "") -> None:
        with self.session() as s:
            s.add(ExpenseRow(service=service, operation=operation, cost_usd=cost_usd, video_id=video_id))
            s.commit()

    def get_daily_spend(self) -> float:
        from sqlalchemy import func
        today = datetime.utcnow().date()
        with self.session() as s:
            result = s.query(func.coalesce(func.sum(ExpenseRow.cost_usd), 0.0)).filter(
                func.date(ExpenseRow.created_at) == today
            ).scalar()
            return float(result)
