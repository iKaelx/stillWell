from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class MemoryType(str, Enum):

    FACT = "fact"

    PREFERENCE = "preference"

    EXPERIENCE = "experience"

    PROBLEM = "problem"

    SOLUTION = "solution"

    ACHIEVEMENT = "achievement"

    PATTERN = "pattern"


class Memory(BaseModel):

    id: str

    content: str

    memory_type: MemoryType

    importance: float = Field(
        default=0.5,
        ge=0,
        le=1
    )

    source: str = ""

    created_at: datetime = Field(
        default_factory=datetime.now
    )

    last_accessed: datetime = Field(
        default_factory=datetime.now
    )