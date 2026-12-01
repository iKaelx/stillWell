from datetime import date, datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class TaskLevel(str, Enum):
    YEARLY = "yearly"
    MONTHLY = "monthly"
    WEEKLY = "weekly"
    DAILY = "daily"


class TaskStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    MISSED = "missed"
    CANCELLED = "cancelled"


class TaskPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Task(BaseModel):

    id: str

    goal_id: str

    parent_id: Optional[str] = None

    title: str

    description: str = ""

    level: TaskLevel

    start_date: date

    due_date: date

    status: TaskStatus = TaskStatus.PENDING

    priority: TaskPriority = TaskPriority.MEDIUM

    estimated_hours: float = Field(
        default=0.0,
        ge=0
    )

    actual_hours: float = Field(
        default=0.0,
        ge=0
    )

    completion_percentage: float = Field(
        default=0.0,
        ge=0,
        le=100
    )

    notes: str = ""

    created_at: datetime = Field(
        default_factory=datetime.now
    )

    updated_at: datetime = Field(
        default_factory=datetime.now
    )

class MonthlyObjective(BaseModel):

    month: str

    objective: str

    key_results: list[str] = Field(
        default_factory=list
    )


class YearlyPlan(BaseModel):

    goal: str

    objectives: list[str] = Field(
        default_factory=list
    )

    monthly_objectives: list[MonthlyObjective] = Field(
        default_factory=list
    )


class WeeklyTaskPlan(BaseModel):

    title: str

    description: str = ""

    estimated_hours: float = Field(
        default=1.0,
        ge=0.25,
        le=8
    )

    priority: TaskPriority = TaskPriority.MEDIUM


class WeeklyPlan(BaseModel):
    week_number: int
    objective: str
    tasks: list[WeeklyTaskPlan]

class DailyTaskPlan(BaseModel):

    title: str

    description: str = ""

    estimated_hours: float = Field(
        default=1.0,
        ge=0.25,
        le=4
    )

    priority: TaskPriority = TaskPriority.MEDIUM

class RawDailyTask(BaseModel):
    title: str = ""
    description: str = ""
    estimated_hours: float = Field(default=0.0, ge=0.0)
    priority: str = "medium"


class RawDailyDay(BaseModel):
    date: str = ""
    day_name: str = ""
    tasks: list[RawDailyTask] = Field(default_factory=list)


class WeeklyDailyPlan(BaseModel):
    days: list[RawDailyDay] = Field(default_factory=list)