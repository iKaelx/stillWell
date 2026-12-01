import asyncio
from datetime import date

import httpx
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.web as web
from database.database import Base
from database.models import GoalDB, TaskDB, TaskExecutionDB


def _client(monkeypatch, tmp_path):
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'web.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(test_engine)
    monkeypatch.setattr(web, "engine", test_engine)
    monkeypatch.setattr(
        web,
        "SessionLocal",
        sessionmaker(bind=test_engine, expire_on_commit=False),
    )
    return test_engine


def _request(method, path, **kwargs):
    async def send():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=web.app),
            base_url="http://testserver",
        ) as client:
            return await client.request(method, path, **kwargs)

    return asyncio.run(send())


def test_web_app_serves_frontend_and_persists_goal(monkeypatch, tmp_path):
    test_engine = _client(monkeypatch, tmp_path)
    response = _request("GET", "/")
    assert response.status_code == 200
    assert "stillwell" in response.text

    response = _request(
        "POST",
        "/api/goals",
        json={
            "title": "Learn to draw",
            "description": "Practice regularly",
            "start_date": "2026-01-01",
            "deadline": "2026-12-31",
        },
    )
    assert response.status_code == 201
    assert response.json()["title"] == "Learn to draw"
    with web.SessionLocal() as db:
        assert db.query(GoalDB).filter_by(title="Learn to draw").count() == 1
    test_engine.dispose()


def test_task_execution_updates_task_and_analytics(monkeypatch, tmp_path):
    test_engine = _client(monkeypatch, tmp_path)
    with web.SessionLocal() as db:
        db.add(
            GoalDB(
                id="goal",
                title="Practice",
                description="",
                start_date=date(2026, 1, 1),
                deadline=date(2026, 12, 31),
                status="active",
            )
        )
        db.add(
            TaskDB(
                id="task",
                goal_id="goal",
                title="Draw",
                description="",
                level="daily",
                start_date=date(2026, 1, 1),
                due_date=date(2026, 12, 31),
                status="pending",
                priority="medium",
                estimated_hours=1,
                actual_hours=0,
                completion_percentage=0,
                notes="",
            )
        )
        db.commit()

    response = _request(
        "POST",
        "/api/tasks/task/execution",
        json={
            "status": "in_progress",
            "completion_percentage": 35,
            "actual_hours": 1.5,
            "difficulty": 3,
            "energy_level": 4,
            "motivation": 5,
            "problems": [],
            "notes": "Good start",
            "date": "2026-02-01",
        },
    )
    assert response.status_code == 200
    with web.SessionLocal() as db:
        task = db.query(TaskDB).filter_by(id="task").one()
        assert task.status == "in_progress"
        assert task.completion_percentage == 35
        assert db.query(TaskExecutionDB).count() == 1
    analytics = _request("GET", "/api/analytics").json()
    assert analytics["stats"]["logs"] == 1
    assert analytics["executions"][0]["completion"] == 35
    test_engine.dispose()


def test_invalid_goal_dates_are_rejected(monkeypatch, tmp_path):
    test_engine = _client(monkeypatch, tmp_path)
    response = _request(
        "POST",
        "/api/goals",
        json={
            "title": "Invalid goal",
            "start_date": "2026-05-01",
            "deadline": "2026-04-30",
        },
    )
    assert response.status_code == 400
    assert "Deadline" in response.json()["detail"]
    test_engine.dispose()


def test_plan_task_list_is_paginated(monkeypatch, tmp_path):
    test_engine = _client(monkeypatch, tmp_path)
    with web.SessionLocal() as db:
        db.add(
            GoalDB(
                id="goal",
                title="Practice",
                description="",
                start_date=date(2026, 1, 1),
                deadline=date(2026, 12, 31),
                status="active",
            )
        )
        db.flush()
        db.add_all(
            [
                TaskDB(
                    id=f"task-{number}",
                    goal_id="goal",
                    title=f"Task {number}",
                    description="",
                    level="daily",
                    start_date=date(2026, 1, 1),
                    due_date=date(2026, 1, 1),
                    status="pending",
                    priority="medium",
                    estimated_hours=1,
                    actual_hours=0,
                    completion_percentage=0,
                    notes="",
                )
                for number in range(101)
            ]
        )
        db.commit()

    response = _request(
        "GET",
        "/api/tasks?goal_id=goal&level=all&paginated=true&page=2",
    )
    assert response.status_code == 200
    assert response.json()["total"] == 101
    assert response.json()["page_count"] == 2
    assert len(response.json()["tasks"]) == 1
    test_engine.dispose()
