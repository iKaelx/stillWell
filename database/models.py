from datetime import date, datetime
import uuid
from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    Integer,
    String,
    Text,
    ForeignKey
)

from sqlalchemy.orm import Mapped, mapped_column

from database.database import Base


class GoalDB(Base):

    __tablename__ = "goals"

    id: Mapped[str] = mapped_column(
    String,
    primary_key=True,
    default=lambda: str(uuid.uuid4())
    )

    title: Mapped[str] = mapped_column(
        String,
        nullable=False
    )

    description: Mapped[str] = mapped_column(
        Text,
        default=""
    )

    start_date: Mapped[date] = mapped_column(
        Date,
        nullable=False
    )

    deadline: Mapped[date] = mapped_column(
        Date,
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String,
        default="active"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.now
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.now,
        onupdate=datetime.now
    )


class TaskDB(Base):

    __tablename__ = "tasks"

    id: Mapped[str] = mapped_column(
    String,
    primary_key=True,
    default=lambda: str(uuid.uuid4())
    )

    goal_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("goals.id"),
        nullable=False
    )

    parent_id: Mapped[str | None] = mapped_column(
        String,
        nullable=True
    )

    title: Mapped[str] = mapped_column(
        String,
        nullable=False
    )

    description: Mapped[str] = mapped_column(
        Text,
        default=""
    )

    level: Mapped[str] = mapped_column(
        String,
        nullable=False
    )

    start_date: Mapped[date] = mapped_column(
        Date,
        nullable=False
    )

    due_date: Mapped[date] = mapped_column(
        Date,
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String,
        default="pending"
    )

    priority: Mapped[str] = mapped_column(
        String,
        default="medium"
    )

    estimated_hours: Mapped[float] = mapped_column(
        Float,
        default=0
    )

    actual_hours: Mapped[float] = mapped_column(
        Float,
        default=0
    )

    completion_percentage: Mapped[float] = mapped_column(
        Float,
        default=0
    )

    notes: Mapped[str] = mapped_column(
        Text,
        default=""
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.now
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.now,
        onupdate=datetime.now
    )


class TaskExecutionDB(Base):

    __tablename__ = "task_execution"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    task_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("tasks.id"),
        nullable=False
    )

    completed: Mapped[bool] = mapped_column(
        Boolean,
        default=False
    )

    completion_percentage: Mapped[float] = mapped_column(
        Float,
        default=0
    )

    actual_hours: Mapped[float] = mapped_column(
        Float,
        default=0
    )

    difficulty: Mapped[int] = mapped_column(
        Integer,
        default=3
    )

    energy_level: Mapped[int] = mapped_column(
        Integer,
        default=3
    )

    motivation: Mapped[int] = mapped_column(
        Integer,
        default=3
    )

    problems: Mapped[str] = mapped_column(
        Text,
        default=""
    )

    notes: Mapped[str] = mapped_column(
        Text,
        default=""
    )

    date: Mapped[date] = mapped_column(
        Date,
        nullable=False
    )


class ConversationDB(Base):

    __tablename__ = "conversations"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    role: Mapped[str] = mapped_column(
        String,
        nullable=False
    )

    message: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.now
    )


class MemoryDB(Base):

    __tablename__ = "memories"

    id: Mapped[str] = mapped_column(
        String,
        primary_key=True
    )

    content: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    memory_type: Mapped[str] = mapped_column(
        String,
        nullable=False
    )

    importance: Mapped[float] = mapped_column(
        Float,
        default=0.5
    )

    source: Mapped[str] = mapped_column(
        String,
        default=""
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.now
    )

    last_accessed: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.now
    )


class TaskHistoryDB(Base):

    __tablename__ = "task_history"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    task_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("tasks.id"),
        nullable=False
    )

    old_value: Mapped[str] = mapped_column(
        Text,
        default=""
    )

    new_value: Mapped[str] = mapped_column(
        Text,
        default=""
    )

    reason: Mapped[str] = mapped_column(
        Text,
        default=""
    )

    agent: Mapped[str] = mapped_column(
        String,
        default=""
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.now
    )