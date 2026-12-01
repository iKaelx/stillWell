from datetime import datetime

from sqlalchemy.orm import Session

from database.models import ConversationDB


def save_message(
    db: Session,
    role: str,
    message: str
) -> ConversationDB:

    conversation = ConversationDB(

        role=role,

        message=message,

        created_at=datetime.now()
    )

    db.add(conversation)

    db.commit()

    db.refresh(conversation)

    return conversation


def get_conversation_history(
    db: Session,
    limit: int = 50
) -> list[ConversationDB]:

    return (
        db.query(ConversationDB)
        .order_by(
            ConversationDB.created_at.desc()
        )
        .limit(limit)
        .all()
    )


def get_all_messages(
    db: Session
) -> list[ConversationDB]:

    return (
        db.query(ConversationDB)
        .order_by(
            ConversationDB.created_at.asc()
        )
        .all()
    )


def clear_conversation(
    db: Session
):

    db.query(
        ConversationDB
    ).delete()

    db.commit()