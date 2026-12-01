import uuid

from sqlalchemy.orm import Session

from memory.semantic import SemanticMemory
from memory.episodic import EpisodicMemory

from models.memory import MemoryType


class MemoryManager:

    def __init__(
        self,
        db: Session
    ):

        self.db = db

        self.semantic = SemanticMemory()

        self.episodic = EpisodicMemory(
            db
        )

    # ========================================================
    # REMEMBER
    # ========================================================

    def remember(
        self,
        content: str,
        memory_type: MemoryType,
        importance: float = 0.5,
        source: str = "agent"
    ):

        memory_id = str(
            uuid.uuid4()
        )

        # --------------------------------
        # SQLite
        # --------------------------------

        memory = self.episodic.remember(

            memory_id=memory_id,

            content=content,

            memory_type=memory_type,

            importance=importance,

            source=source
        )

        # --------------------------------
        # ChromaDB
        # --------------------------------

        self.semantic.add_memory(

            memory_id=memory_id,

            content=content,

            metadata={
                "memory_type": memory_type.value,
                "importance": importance,
                "source": source
            }
        )

        return memory

    # ========================================================
    # SEARCH
    # ========================================================

    def search(
        self,
        query: str,
        limit: int = 5
    ):

        results = self.semantic.search(
            query,
            limit
        )

        return results

    # ========================================================
    # SEARCH SQL
    # ========================================================

    def search_exact(
        self,
        query: str,
        limit: int = 10
    ):

        return self.episodic.search(
            query,
            limit
        )

    # ========================================================
    # COUNT
    # ========================================================

    def count(self):

        return self.semantic.count()