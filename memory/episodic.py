from datetime import datetime

from sqlalchemy.orm import Session

from database.repositories.memories import (
    create_memory,
    search_memories
)

from models.memory import (
    Memory,
    MemoryType
)


class EpisodicMemory:

    def __init__(self, db: Session):

        self.db = db

    # ========================================================
    # STORE EXPERIENCE
    # ========================================================

    def remember(
        self,
        memory_id: str,
        content: str,
        memory_type: MemoryType,
        importance: float = 0.5,
        source: str = ""
    ):

        memory = Memory(

            id=memory_id,

            content=content,

            memory_type=memory_type,

            importance=importance,

            source=source,

            created_at=datetime.now(),

            last_accessed=datetime.now()
        )

        return create_memory(
            self.db,
            memory
        )

    # ========================================================
    # SEARCH SQL MEMORY
    # ========================================================

    def search(
        self,
        query: str,
        limit: int = 10
    ):

        return search_memories(
            self.db,
            query,
            limit
        )