"""SQLAlchemy-модель задачи."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, Index, String, Uuid, false, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

TITLE_MAX_LENGTH = 500


class Task(Base):
    """Задача пользователя."""

    __tablename__ = "tasks"
    __table_args__ = (
        CheckConstraint("char_length(btrim(title)) > 0", name="title_not_blank"),
        # Основной сценарий: список по статусу, отсортированный по дате создания.
        Index("ix_tasks_is_completed_created_at", "is_completed", "created_at"),
        Index("ix_tasks_created_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    title: Mapped[str] = mapped_column(String(TITLE_MAX_LENGTH), nullable=False)
    is_completed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    def __repr__(self) -> str:
        return f"Task(id={self.id!s}, is_completed={self.is_completed})"
