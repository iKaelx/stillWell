from datetime import datetime
from sqlalchemy.orm import Session

from database.models import (
    GoalDB,
    TaskDB,
    TaskExecutionDB,
    TaskHistoryDB,
)
from models.goal import Goal


def create_goal(
    db: Session,
    goal: Goal
) -> GoalDB:

    db_goal = GoalDB(
        id=goal.id,
        title=goal.title,
        description=goal.description,
        start_date=goal.start_date,
        deadline=goal.deadline,
        status=goal.status.value,
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    db.add(db_goal)
    db.commit()
    db.refresh(db_goal)

    return db_goal


def get_goal(
    db: Session,
    goal_id: str
) -> GoalDB | None:

    return (
        db.query(GoalDB)
        .filter(GoalDB.id == goal_id)
        .first()
    )


def get_all_goals(
    db: Session
) -> list[GoalDB]:

    return (
        db.query(GoalDB)
        .order_by(GoalDB.created_at.desc())
        .all()
    )


def update_goal(
    db: Session,
    goal_id: str,
    **updates
) -> GoalDB | None:

    goal = get_goal(db, goal_id)

    if goal is None:
        return None

    for key, value in updates.items():

        if hasattr(goal, key):
            setattr(goal, key, value)

    goal.updated_at = datetime.now()

    db.commit()
    db.refresh(goal)

    return goal


def delete_goal(
    db: Session,
    goal_id: str
) -> bool:

    goal = get_goal(db, goal_id)

    if goal is None:
        return False

    task_ids = [
        row[0]
        for row in db.query(TaskDB.id)
        .filter(TaskDB.goal_id == goal_id)
        .all()
    ]
    if task_ids:
        db.query(TaskExecutionDB).filter(
            TaskExecutionDB.task_id.in_(task_ids)
        ).delete(synchronize_session=False)
        db.query(TaskHistoryDB).filter(
            TaskHistoryDB.task_id.in_(task_ids)
        ).delete(synchronize_session=False)
        db.query(TaskDB).filter(
            TaskDB.id.in_(task_ids)
        ).delete(synchronize_session=False)

    db.delete(goal)
    db.commit()

    return True