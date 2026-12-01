from datetime import date, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from agents.daily_planner import format_weekly_tasks
from agents.monthly_planner import MonthlyPlan, validate_monthly_plan
from agents.planner import MonthlyObjective, YearlyPlan
from database.database import Base
from database.models import (
    GoalDB,
    TaskDB,
    TaskExecutionDB,
    TaskHistoryDB,
)
from database.repositories.goals import delete_goal
from database.repositories.tasks import (
    delete_task,
    record_task_execution,
    update_task,
)
from database.repositories.conversations import (
    clear_conversation,
    get_all_messages,
    save_message,
)
from database.repositories.memories import (
    create_memory,
    delete_memory,
    search_memories,
)
from models.analysis import TaskExecution
from models.memory import Memory, MemoryType
from models.task import RawDailyDay, RawDailyTask, WeeklyDailyPlan, WeeklyPlan, WeeklyTaskPlan
from services import planning_service
from services.planning_service import get_month_weeks


@pytest.fixture
def db_session(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    with session_factory() as session:
        yield session
    engine.dispose()


def _create_goal_and_task(db, *, parent_id=None, title="Task"):
    goal = db.query(GoalDB).first()
    if goal is None:
        goal = GoalDB(
            id="goal",
            title="Test goal",
            description="",
            start_date=date(2026, 1, 1),
            deadline=date(2026, 12, 31),
            status="active",
        )
        db.add(goal)
        db.flush()
    task = TaskDB(
        id=title.lower().replace(" ", "-"),
        goal_id=goal.id,
        parent_id=parent_id,
        title=title,
        description="",
        level="daily",
        start_date=date(2026, 1, 5),
        due_date=date(2026, 1, 5),
        status="pending",
        priority="medium",
        estimated_hours=1,
        actual_hours=0,
        completion_percentage=0,
        notes="",
    )
    db.add(task)
    db.flush()
    return goal, task


@pytest.mark.parametrize(
    ("year", "month"),
    [(2026, 2), (2026, 4), (2026, 8), (2027, 1)],
)
def test_calendar_weeks_cover_each_month_weekday(year, month):
    weeks = get_month_weeks(year, month)
    month_start = date(year, month, 1)
    month_end = date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)
    actual = {
        day
        for week in weeks
        for day in week["days"]
        if month_start <= day <= month_end and day.weekday() < 5
    }
    expected = {
        month_start + timedelta(days=offset)
        for offset in range((month_end - month_start).days + 1)
        if (month_start + timedelta(days=offset)).weekday() < 5
    }

    assert 4 <= len(weeks) <= 5
    assert actual == expected
    assert all(week["start"].weekday() == 0 for week in weeks)


def test_monthly_plan_validation_accepts_five_calendar_weeks():
    plan = MonthlyPlan(
        weeks=[
            WeeklyPlan(
                week_number=week,
                objective=f"Objective {week}",
                tasks=[
                    WeeklyTaskPlan(title=f"Task {index}", estimated_hours=4)
                    for index in range(3)
                ],
            )
            for week in range(1, 6)
        ]
    )

    assert validate_monthly_plan(plan, expected_weeks=5) == []


def test_daily_planner_formats_string_tasks_as_actionable_inputs():
    formatted = format_weekly_tasks(["Study the core concepts"])

    assert "1. Study the core concepts" in formatted
    assert "1. \n" not in formatted


def test_task_execution_persists_selected_status_and_notes(db_session):
    _, task = _create_goal_and_task(db_session)
    execution = TaskExecution(
        task_id=task.id,
        completion_percentage=25,
        actual_hours=0.5,
        date=date(2026, 1, 5),
        notes="Logged progress",
    )

    record_task_execution(
        db_session,
        execution,
        task_status="cancelled",
        task_notes="Stopped by user",
    )

    assert task.status == "cancelled"
    assert task.completion_percentage == 25
    assert task.actual_hours == 0.5
    assert task.notes == "Stopped by user"
    assert db_session.query(TaskExecutionDB).count() == 1


def test_task_execution_rejects_missing_task_without_orphaning_log(db_session):
    execution = TaskExecution(
        task_id="missing",
        date=date(2026, 1, 5),
    )

    with pytest.raises(ValueError, match="Task not found"):
        record_task_execution(db_session, execution)

    assert db_session.query(TaskExecutionDB).count() == 0


def test_deleting_task_removes_descendants_and_history(db_session):
    _, parent = _create_goal_and_task(db_session, title="Parent")
    _, child = _create_goal_and_task(
        db_session,
        parent_id=parent.id,
        title="Child",
    )
    update_task(db_session, child.id, status="in_progress")
    record_task_execution(
        db_session,
        TaskExecution(task_id=child.id, date=date(2026, 1, 5)),
    )

    assert delete_task(db_session, parent.id)
    assert db_session.query(TaskDB).count() == 0
    assert db_session.query(TaskHistoryDB).count() == 0
    assert db_session.query(TaskExecutionDB).count() == 0


def test_deleting_goal_removes_task_history_and_executions(db_session):
    goal, task = _create_goal_and_task(db_session)
    update_task(db_session, task.id, status="completed")
    record_task_execution(
        db_session,
        TaskExecution(task_id=task.id, completed=True, date=date(2026, 1, 5)),
    )

    assert delete_goal(db_session, goal.id)
    assert db_session.query(GoalDB).count() == 0
    assert db_session.query(TaskDB).count() == 0
    assert db_session.query(TaskHistoryDB).count() == 0
    assert db_session.query(TaskExecutionDB).count() == 0


def test_memory_and_conversation_repositories_support_crud(db_session):
    memory = Memory(
        id="memory",
        content="Morning study sessions work best.",
        memory_type=MemoryType.PREFERENCE,
        importance=0.9,
    )
    saved_memory = create_memory(db_session, memory)
    save_message(db_session, "user", "I prefer studying in the morning.")
    save_message(db_session, "assistant", "I will keep that in mind.")

    assert search_memories(db_session, "morning")[0].id == saved_memory.id
    assert [message.role for message in get_all_messages(db_session)] == [
        "user",
        "assistant",
    ]

    assert delete_memory(db_session, saved_memory.id)
    clear_conversation(db_session)
    assert search_memories(db_session, "morning") == []
    assert get_all_messages(db_session) == []


def _fake_year_plan():
    months = [
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December",
    ]
    return YearlyPlan(
        goal="Test goal",
        objectives=[],
        monthly_objectives=[
            MonthlyObjective(
                month=month,
                objective=f"Objective for {month}",
                key_results=["Result one", "Result two"],
            )
            for month in months
        ],
    )


def _fake_month_plan(*, weeks_count=4, **_kwargs):
    return MonthlyPlan(
        weeks=[
            WeeklyPlan(
                week_number=week,
                objective=f"Week {week}",
                tasks=[
                    WeeklyTaskPlan(title=f"Work {index}", estimated_hours=4)
                    for index in range(3)
                ],
            )
            for week in range(1, weeks_count + 1)
        ]
    )


def _fake_daily_plan(*, start_date, **_kwargs):
    monday = date.fromisoformat(start_date)
    return WeeklyDailyPlan(
        days=[
            RawDailyDay(
                date=(monday + timedelta(days=offset)).isoformat(),
                day_name=(monday + timedelta(days=offset)).strftime("%A"),
                tasks=[
                    RawDailyTask(
                        title="Planned task",
                        description="Generated test task",
                        estimated_hours=1,
                    )
                ],
            )
            for offset in range(5)
        ]
    )


def test_year_plan_saves_all_calendar_weeks_atomically(monkeypatch, tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'year.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(planning_service, "SessionLocal", session_factory)
    monkeypatch.setattr(planning_service, "generate_yearly_plan", lambda **_: _fake_year_plan())
    monkeypatch.setattr(planning_service, "generate_monthly_plan", _fake_month_plan)
    monkeypatch.setattr(planning_service, "generate_daily_plan", _fake_daily_plan)

    goal_id = planning_service.generate_and_save_year(
        goal_title="Test goal",
        description="Offline planner integration test",
        deadline="2026-12-31",
        year=2026,
    )

    with session_factory() as db:
        assert db.query(GoalDB).filter_by(id=goal_id).count() == 1
        assert db.query(TaskDB).filter_by(goal_id=goal_id, level="yearly").count() == 1
        assert db.query(TaskDB).filter_by(goal_id=goal_id, level="monthly").count() == 12
        assert db.query(TaskDB).filter_by(goal_id=goal_id, level="weekly").count() == sum(
            len(get_month_weeks(2026, month)) for month in range(1, 13)
        )
        daily_tasks = (
            db.query(TaskDB)
            .filter_by(goal_id=goal_id, level="daily")
            .all()
        )
        assert all(task.start_date.weekday() < 5 for task in daily_tasks)
        assert len(daily_tasks) == sum(
            (date(2026, 1, 1) + timedelta(days=offset)).weekday() < 5
            for offset in range(365)
        )
    engine.dispose()


def test_year_plan_does_not_persist_when_generation_fails(monkeypatch, tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'rollback.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(planning_service, "SessionLocal", session_factory)
    monkeypatch.setattr(planning_service, "generate_yearly_plan", lambda **_: _fake_year_plan())
    calls = 0

    def fail_on_second_month(**kwargs):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise RuntimeError("simulated planner failure")
        return _fake_month_plan(**kwargs)

    monkeypatch.setattr(planning_service, "generate_monthly_plan", fail_on_second_month)
    monkeypatch.setattr(planning_service, "generate_daily_plan", _fake_daily_plan)

    with pytest.raises(RuntimeError, match="simulated planner failure"):
        planning_service.generate_and_save_year(
            goal_title="Test goal",
            description="Offline rollback test",
            deadline="2026-12-31",
            year=2026,
        )

    with session_factory() as db:
        assert db.query(GoalDB).count() == 0
        assert db.query(TaskDB).count() == 0
    engine.dispose()


def test_year_plan_rolls_back_when_database_save_fails(monkeypatch, tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'save-failure.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(planning_service, "SessionLocal", session_factory)
    monkeypatch.setattr(planning_service, "generate_yearly_plan", lambda **_: _fake_year_plan())
    monkeypatch.setattr(planning_service, "generate_monthly_plan", _fake_month_plan)
    monkeypatch.setattr(planning_service, "generate_daily_plan", _fake_daily_plan)
    original_create_task = planning_service.create_task
    saves = 0

    def fail_during_save(*args, **kwargs):
        nonlocal saves
        saves += 1
        if saves == 5:
            raise RuntimeError("simulated database failure")
        return original_create_task(*args, **kwargs)

    monkeypatch.setattr(planning_service, "create_task", fail_during_save)

    with pytest.raises(RuntimeError, match="simulated database failure"):
        planning_service.generate_and_save_year(
            goal_title="Test goal",
            description="Offline database rollback test",
            deadline="2026-12-31",
            year=2026,
        )

    with session_factory() as db:
        assert db.query(GoalDB).count() == 0
        assert db.query(TaskDB).count() == 0
    engine.dispose()


def test_year_plan_rejects_deadline_before_end_of_planning_year(monkeypatch, tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'invalid-deadline.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(planning_service, "SessionLocal", session_factory)
    monkeypatch.setattr(
        planning_service,
        "generate_yearly_plan",
        lambda **_: pytest.fail("The LLM must not run for an invalid deadline."),
    )

    with pytest.raises(ValueError, match="December 31"):
        planning_service.generate_and_save_year(
            goal_title="Test goal",
            description="Invalid deadline test",
            deadline="2026-12-30",
            year=2026,
        )

    with session_factory() as db:
        assert db.query(GoalDB).count() == 0
    engine.dispose()
