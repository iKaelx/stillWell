from datetime import date
from pydantic import BaseModel, Field


class TaskExecution(BaseModel):

    task_id: str

    completed: bool = False

    completion_percentage: float = Field(
        default=0,
        ge=0,
        le=100
    )

    actual_hours: float = Field(
        default=0,
        ge=0
    )

    difficulty: int = Field(
        default=3,
        ge=1,
        le=5
    )

    energy_level: int = Field(
        default=3,
        ge=1,
        le=5
    )

    motivation: int = Field(
        default=3,
        ge=1,
        le=5
    )

    problems: list[str] = Field(
        default_factory=list
    )

    notes: str = ""

    date: date


class PerformanceAnalysis(BaseModel):

    completion_rate: float = 0

    completed_tasks: list[str] = Field(
        default_factory=list
    )

    missed_tasks: list[str] = Field(
        default_factory=list
    )

    strong_areas: list[str] = Field(
        default_factory=list
    )

    weak_areas: list[str] = Field(
        default_factory=list
    )

    patterns: list[str] = Field(
        default_factory=list
    )

    problems: list[str] = Field(
        default_factory=list
    )

    recommendations: list[str] = Field(
        default_factory=list
    )

    required_changes: list[str] = Field(
        default_factory=list
    )