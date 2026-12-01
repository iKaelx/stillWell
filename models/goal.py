from datetime import date
from enum import Enum
from pydantic import BaseModel


class GoalStatus(str, Enum):
    ACTIVE = "active"
    COMPLETED = "completed"
    PAUSED = "paused"
    CANCELLED = "cancelled"


class Goal(BaseModel):
    id: str

    title: str

    description: str = ""

    start_date: date

    deadline: date

    status: GoalStatus = GoalStatus.ACTIVE

    created_at: date

    updated_at: date