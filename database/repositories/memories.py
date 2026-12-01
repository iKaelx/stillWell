from datetime import datetime

from sqlalchemy.orm import Session

from database.models import MemoryDB

from models.memory import Memory


# ============================================================
# CREATE MEMORY
# ============================================================

def create_memory(
    db: Session,
    memory: Memory
) -> MemoryDB:

    db_memory = MemoryDB(

        id=memory.id,

        content=memory.content,

        memory_type=memory.memory_type.value,

        importance=memory.importance,

        source=memory.source,

        created_at=datetime.now(),

        last_accessed=datetime.now()
    )

    db.add(db_memory)

    db.commit()

    db.refresh(db_memory)

    return db_memory


# ============================================================
# GET MEMORY
# ============================================================

def get_memory(
    db: Session,
    memory_id: str
) -> MemoryDB | None:

    return (
        db.query(MemoryDB)
        .filter(
            MemoryDB.id == memory_id
        )
        .first()
    )


# ============================================================
# GET ALL MEMORIES
# ============================================================

def get_all_memories(
    db: Session
) -> list[MemoryDB]:

    return (
        db.query(MemoryDB)
        .order_by(
            MemoryDB.created_at.desc()
        )
        .all()
    )


# ============================================================
# GET MEMORIES BY TYPE
# ============================================================

def get_memories_by_type(
    db: Session,
    memory_type: str
) -> list[MemoryDB]:

    return (
        db.query(MemoryDB)
        .filter(
            MemoryDB.memory_type == memory_type
        )
        .order_by(
            MemoryDB.importance.desc()
        )
        .all()
    )


# ============================================================
# SEARCH BASIC MEMORY
# ============================================================

def search_memories(
    db: Session,
    query: str,
    limit: int = 10
) -> list[MemoryDB]:

    return (
        db.query(MemoryDB)
        .filter(
            MemoryDB.content.ilike(
                f"%{query}%"
            )
        )
        .order_by(
            MemoryDB.importance.desc()
        )
        .limit(limit)
        .all()
    )


# ============================================================
# UPDATE ACCESS TIME
# ============================================================

def mark_memory_accessed(
    db: Session,
    memory_id: str
):

    memory = get_memory(
        db,
        memory_id
    )

    if memory is None:
        return None

    memory.last_accessed = datetime.now()

    db.commit()

    db.refresh(memory)

    return memory


# ============================================================
# DELETE MEMORY
# ============================================================

def delete_memory(
    db: Session,
    memory_id: str
) -> bool:

    memory = get_memory(
        db,
        memory_id
    )

    if memory is None:
        return False

    db.delete(memory)

    db.commit()

    return True