from datetime import datetime, date
import json

from sqlalchemy.orm import Session

from database.models import (
    TaskDB,
    TaskExecutionDB,
    TaskHistoryDB
)

from models.task import Task
from models.analysis import TaskExecution


# ============================================================
# CREATE TASK
# ============================================================

def create_task(
    db: Session,
    task: Task
) -> TaskDB:

    db_task = TaskDB(
        id=task.id,
        goal_id=task.goal_id,
        parent_id=task.parent_id,
        title=task.title,
        description=task.description,
        level=task.level.value,
        start_date=task.start_date,
        due_date=task.due_date,
        status=task.status.value,
        priority=task.priority.value,
        estimated_hours=task.estimated_hours,
        actual_hours=task.actual_hours,
        completion_percentage=task.completion_percentage,
        notes=task.notes,
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    db.add(db_task)
    db.commit()
    db.refresh(db_task)

    return db_task


# ============================================================
# GET TASK
# ============================================================

def get_task(
    db: Session,
    task_id: str
) -> TaskDB | None:

    return (
        db.query(TaskDB)
        .filter(TaskDB.id == task_id)
        .first()
    )


# ============================================================
# GET ALL TASKS
# ============================================================

def get_all_tasks(
    db: Session
) -> list[TaskDB]:

    return (
        db.query(TaskDB)
        .order_by(TaskDB.due_date.asc())
        .all()
    )


# ============================================================
# GET TASKS BY LEVEL
# ============================================================

def get_tasks_by_level(
    db: Session,
    level: str
) -> list[TaskDB]:

    return (
        db.query(TaskDB)
        .filter(TaskDB.level == level)
        .order_by(TaskDB.due_date.asc())
        .all()
    )


# ============================================================
# GET TASKS BY GOAL
# ============================================================

def get_tasks_by_goal(
    db: Session,
    goal_id: str
) -> list[TaskDB]:

    return (
        db.query(TaskDB)
        .filter(TaskDB.goal_id == goal_id)
        .order_by(TaskDB.due_date.asc())
        .all()
    )


# ============================================================
# GET CHILD TASKS
# ============================================================

def get_child_tasks(
    db: Session,
    parent_id: str
) -> list[TaskDB]:

    return (
        db.query(TaskDB)
        .filter(TaskDB.parent_id == parent_id)
        .order_by(TaskDB.due_date.asc())
        .all()
    )


# ============================================================
# UPDATE TASK
# ============================================================

def update_task(
    db: Session,
    task_id: str,
    reason: str = "",
    agent: str = "",
    **updates
) -> TaskDB | None:

    task = get_task(db, task_id)

    if task is None:
        return None

    invalid_keys = [
        key for key in updates
        if not hasattr(task, key)
    ]
    if invalid_keys:
        raise ValueError(
            f"Unsupported task fields: {', '.join(invalid_keys)}"
        )

    old_values = {}

    for key, value in updates.items():
        old_values[key] = str(getattr(task, key))
        setattr(task, key, value)

    task.updated_at = datetime.now()

    # Record history
    history = TaskHistoryDB(
        task_id=task_id,
        old_value=json.dumps(
            old_values
        ),
        new_value=json.dumps(
            {
                key: str(value)
                for key, value in updates.items()
            }
        ),
        reason=reason,
        agent=agent,
        created_at=datetime.now()
    )

    db.add(history)

    db.commit()
    db.refresh(task)

    return task


# ============================================================
# DELETE TASK
# ============================================================

def delete_task(
    db: Session,
    task_id: str
) -> bool:

    task = get_task(db, task_id)

    if task is None:
        return False

    task_ids = {task_id}
    frontier = [task_id]
    while frontier:
        children = [
            row[0]
            for row in db.query(TaskDB.id)
            .filter(TaskDB.parent_id.in_(frontier))
            .all()
        ]
        frontier = [child for child in children if child not in task_ids]
        task_ids.update(frontier)

    db.query(TaskExecutionDB).filter(
        TaskExecutionDB.task_id.in_(task_ids)
    ).delete(synchronize_session=False)
    db.query(TaskHistoryDB).filter(
        TaskHistoryDB.task_id.in_(task_ids)
    ).delete(synchronize_session=False)
    db.query(TaskDB).filter(
        TaskDB.id.in_(task_ids)
    ).delete(synchronize_session=False)
    db.commit()

    return True


# ============================================================
# RECORD TASK EXECUTION
# ============================================================

def record_task_execution(
    db: Session,
    execution: TaskExecution,
    *,
    task_status: str | None = None,
    task_notes: str | None = None,
) -> TaskExecutionDB:

    task = get_task(db, execution.task_id)
    if task is None:
        raise ValueError(f"Task not found: {execution.task_id}")
    if task_status is not None and task_status not in {
        "pending",
        "in_progress",
        "completed",
        "missed",
        "cancelled",
    }:
        raise ValueError(f"Unsupported task status: {task_status}")

    db_execution = TaskExecutionDB(

        task_id=execution.task_id,

        completed=execution.completed,

        completion_percentage=(
            execution.completion_percentage
        ),

        actual_hours=execution.actual_hours,

        difficulty=execution.difficulty,

        energy_level=execution.energy_level,

        motivation=execution.motivation,

        problems=json.dumps(
            execution.problems
        ),

        notes=execution.notes,

        date=execution.date
    )

    db.add(db_execution)

    # Update task
    task.actual_hours = execution.actual_hours
    task.completion_percentage = execution.completion_percentage
    if task_notes is not None:
        task.notes = task_notes

    if task_status is not None:
        task.status = task_status

    elif execution.completed:
        task.status = "completed"

    elif execution.completion_percentage > 0:
        task.status = "in_progress"

    else:
        task.status = "missed"

    task.updated_at = datetime.now()

    db.commit()
    db.refresh(db_execution)

    return db_execution


# ============================================================
# GET TASK EXECUTIONS
# ============================================================

def get_task_executions(
    db: Session,
    task_id: str
) -> list[TaskExecutionDB]:

    return (
        db.query(TaskExecutionDB)
        .filter(
            TaskExecutionDB.task_id == task_id
        )
        .order_by(
            TaskExecutionDB.date.desc()
        )
        .all()
    )


# ============================================================
# GET EXECUTIONS BY DATE
# ============================================================

def get_executions_by_date(
    db: Session,
    execution_date: date
) -> list[TaskExecutionDB]:

    return (
        db.query(TaskExecutionDB)
        .filter(
            TaskExecutionDB.date == execution_date
        )
        .all()
    )