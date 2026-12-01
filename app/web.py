import json
import uuid
from contextlib import asynccontextmanager
from datetime import date, datetime
from pathlib import Path

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import case
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse
from starlette.staticfiles import StaticFiles
from starlette.routing import Mount, Route

from agents.llm import get_llm
from config.settings import GROQ_API_KEY
from database import models  # noqa: F401
from database.database import Base, SessionLocal, engine
from database.models import (
    ConversationDB,
    GoalDB,
    MemoryDB,
    TaskDB,
    TaskExecutionDB,
)
from database.repositories.conversations import clear_conversation, get_all_messages, save_message
from database.repositories.goals import delete_goal
from database.repositories.memories import search_memories
from database.repositories.tasks import record_task_execution
from models.analysis import TaskExecution
from services.planning_service import generate_and_save_year


ROOT = Path(__file__).resolve().parent
STATIC_DIR = ROOT / "static"


class GoalInput(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=5000)
    start_date: date
    deadline: date
    status: str = "active"


class MemoryInput(BaseModel):
    content: str = Field(min_length=1, max_length=10000)
    memory_type: str = "fact"
    importance: float = Field(default=0.5, ge=0, le=1)
    source: str = Field(default="manual", max_length=200)


class ExecutionInput(BaseModel):
    status: str
    completion_percentage: float = Field(ge=0, le=100)
    actual_hours: float = Field(ge=0)
    difficulty: int = Field(ge=1, le=5)
    energy_level: int = Field(ge=1, le=5)
    motivation: int = Field(ge=1, le=5)
    problems: list[str] = Field(default_factory=list)
    notes: str = ""
    date: date


class PlanInput(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=5000)
    deadline: date
    year: int = Field(ge=2020, le=2100)


def _json_value(value):
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value


def _serialize(model, fields):
    return {field: _json_value(getattr(model, field)) for field in fields}


def _goal(goal):
    return _serialize(
        goal,
        ("id", "title", "description", "start_date", "deadline", "status"),
    )


def _task(task):
    return _serialize(
        task,
        (
            "id", "goal_id", "parent_id", "title", "description", "level",
            "start_date", "due_date", "status", "priority", "estimated_hours",
            "actual_hours", "completion_percentage", "notes",
        ),
    )


def _memory(memory):
    return _serialize(
        memory,
        ("id", "content", "memory_type", "importance", "source", "created_at"),
    )


def _message(message):
    return _serialize(message, ("id", "role", "message", "created_at"))


async def _payload(request: Request, schema):
    try:
        return schema.model_validate(await request.json())
    except (ValueError, ValidationError) as exc:
        detail = exc.errors() if isinstance(exc, ValidationError) else "Request body must be valid JSON."
        raise HTTPException(status_code=400, detail=detail) from exc


async def home(request: Request):
    return FileResponse(STATIC_DIR / "index.html")


async def http_exception(request: Request, exc: HTTPException):
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers=exc.headers)


async def dashboard(request: Request):
    today = date.today()
    with SessionLocal() as db:
        goals = db.query(GoalDB).order_by(GoalDB.created_at.desc()).all()
        tasks = (
            db.query(TaskDB)
            .filter(TaskDB.start_date <= today, TaskDB.due_date >= today)
            .order_by(
                case(
                    (TaskDB.priority == "high", 0),
                    (TaskDB.priority == "medium", 1),
                    else_=2,
                ),
                TaskDB.due_date.asc(),
            )
            .limit(8)
            .all()
        )
        task_count = db.query(TaskDB).count()
        completed_count = db.query(TaskDB).filter(TaskDB.status == "completed").count()
        memory_count = db.query(MemoryDB).count()
        due_today = (
            db.query(TaskDB)
            .filter(TaskDB.start_date <= today, TaskDB.due_date >= today)
            .count()
        )
        return JSONResponse(
            {
                "date": today.isoformat(),
                "goals": [_goal(goal) for goal in goals],
                "today_tasks": [_task(task) for task in tasks],
                "stats": {
                    "goal_count": len(goals),
                    "active_goals": sum(goal.status == "active" for goal in goals),
                    "task_count": task_count,
                    "completed_tasks": completed_count,
                    "memory_count": memory_count,
                    "due_today": due_today,
                    "completion_rate": round(completed_count / task_count * 100) if task_count else 0,
                },
            }
        )


async def list_goals(request: Request):
    with SessionLocal() as db:
        goals = db.query(GoalDB).order_by(GoalDB.created_at.desc()).all()
        return JSONResponse([_goal(goal) for goal in goals])


async def create_goal(request: Request):
    payload = await _payload(request, GoalInput)
    title = payload.title.strip()
    if not title:
        raise HTTPException(status_code=400, detail="A goal title is required.")
    if payload.deadline < payload.start_date:
        raise HTTPException(status_code=400, detail="Deadline must be on or after the start date.")
    if payload.status not in {"active", "completed", "paused", "cancelled"}:
        raise HTTPException(status_code=400, detail="Unsupported goal status.")
    with SessionLocal() as db:
        goal = GoalDB(
            id=str(uuid.uuid4()),
            title=title,
            description=payload.description.strip(),
            start_date=payload.start_date,
            deadline=payload.deadline,
            status=payload.status,
        )
        db.add(goal)
        db.commit()
        db.refresh(goal)
        return JSONResponse(_goal(goal), status_code=201)


async def update_goal(request: Request):
    goal_id = request.path_params["goal_id"]
    payload = await _payload(request, GoalInput)
    title = payload.title.strip()
    if not title:
        raise HTTPException(status_code=400, detail="A goal title is required.")
    if payload.deadline < payload.start_date:
        raise HTTPException(status_code=400, detail="Deadline must be on or after the start date.")
    if payload.status not in {"active", "completed", "paused", "cancelled"}:
        raise HTTPException(status_code=400, detail="Unsupported goal status.")
    with SessionLocal() as db:
        goal = db.query(GoalDB).filter(GoalDB.id == goal_id).first()
        if goal is None:
            raise HTTPException(status_code=404, detail="Goal not found.")
        goal.title = title
        goal.description = payload.description.strip()
        goal.start_date = payload.start_date
        goal.deadline = payload.deadline
        goal.status = payload.status
        db.commit()
        db.refresh(goal)
        return JSONResponse(_goal(goal))


async def remove_goal(request: Request):
    with SessionLocal() as db:
        if not delete_goal(db, request.path_params["goal_id"]):
            raise HTTPException(status_code=404, detail="Goal not found.")
    return JSONResponse({"deleted": True})


async def list_tasks(request: Request):
    selected_date = request.query_params.get("date")
    goal_id = request.query_params.get("goal_id")
    level = request.query_params.get("level")
    with SessionLocal() as db:
        query = db.query(TaskDB)
        if selected_date:
            try:
                task_date = date.fromisoformat(selected_date)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail="Date must use YYYY-MM-DD.") from exc
            query = query.filter(TaskDB.start_date <= task_date, TaskDB.due_date >= task_date)
        if goal_id:
            query = query.filter(TaskDB.goal_id == goal_id)
        if level and level != "all":
            level_aliases = {
                "yearly": ("yearly", "year"),
                "monthly": ("monthly", "month"),
                "weekly": ("weekly", "week"),
                "daily": ("daily", "day"),
            }
            if level not in level_aliases:
                raise HTTPException(status_code=400, detail="Unsupported task level.")
            query = query.filter(TaskDB.level.in_(level_aliases[level]))
        ordered = query.order_by(TaskDB.start_date.asc(), TaskDB.due_date.asc())
        if request.query_params.get("paginated") == "true":
            page_number = request.query_params.get("page", "1")
            try:
                page_number = int(page_number)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail="Page must be a positive integer.") from exc
            if page_number < 1:
                raise HTTPException(status_code=400, detail="Page must be a positive integer.")
            page_size = 100
            total = ordered.count()
            page_count = max(1, (total + page_size - 1) // page_size)
            tasks = ordered.offset((page_number - 1) * page_size).limit(page_size).all()
            return JSONResponse(
                {
                    "tasks": [_task(task) for task in tasks],
                    "total": total,
                    "page": page_number,
                    "page_count": page_count,
                    "page_size": page_size,
                }
            )
        tasks = ordered.all()
        return JSONResponse([_task(task) for task in tasks])


async def save_execution(request: Request):
    payload = await _payload(request, ExecutionInput)
    if payload.status not in {"pending", "in_progress", "completed", "missed", "cancelled"}:
        raise HTTPException(status_code=400, detail="Unsupported task status.")
    with SessionLocal() as db:
        task = db.query(TaskDB).filter(TaskDB.id == request.path_params["task_id"]).first()
        if task is None:
            raise HTTPException(status_code=404, detail="Task not found.")
        execution = TaskExecution(
            task_id=task.id,
            completed=payload.status == "completed",
            completion_percentage=100 if payload.status == "completed" else payload.completion_percentage,
            actual_hours=payload.actual_hours,
            difficulty=payload.difficulty,
            energy_level=payload.energy_level,
            motivation=payload.motivation,
            problems=payload.problems,
            notes=payload.notes,
            date=payload.date,
        )
        record_task_execution(
            db,
            execution,
            task_status=payload.status,
            task_notes=payload.notes,
        )
        return JSONResponse({"saved": True})


async def list_memories(request: Request):
    search = request.query_params.get("q", "").strip()
    memory_type = request.query_params.get("type", "all")
    with SessionLocal() as db:
        memories = (
            search_memories(db, search, limit=100)
            if search
            else db.query(MemoryDB).order_by(MemoryDB.importance.desc(), MemoryDB.created_at.desc()).limit(100).all()
        )
        if memory_type != "all":
            memories = [memory for memory in memories if memory.memory_type == memory_type]
        return JSONResponse([_memory(memory) for memory in memories])


async def create_memory(request: Request):
    payload = await _payload(request, MemoryInput)
    content = payload.content.strip()
    if not content:
        raise HTTPException(status_code=400, detail="Memory content is required.")
    if payload.memory_type not in {
        "fact", "preference", "experience", "problem", "solution", "achievement", "pattern",
    }:
        raise HTTPException(status_code=400, detail="Unsupported memory type.")
    with SessionLocal() as db:
        memory = MemoryDB(
            id=str(uuid.uuid4()),
            content=content,
            memory_type=payload.memory_type,
            importance=payload.importance,
            source=payload.source.strip() or "manual",
        )
        db.add(memory)
        db.commit()
        db.refresh(memory)
        return JSONResponse(_memory(memory), status_code=201)


async def remove_memory(request: Request):
    with SessionLocal() as db:
        memory = db.query(MemoryDB).filter(MemoryDB.id == request.path_params["memory_id"]).first()
        if memory is None:
            raise HTTPException(status_code=404, detail="Memory not found.")
        db.delete(memory)
        db.commit()
    return JSONResponse({"deleted": True})


async def analytics(request: Request):
    with SessionLocal() as db:
        executions = db.query(TaskExecutionDB).order_by(TaskExecutionDB.date.desc()).limit(100).all()
        tasks = db.query(TaskDB).all()
        rows = []
        for item in executions:
            try:
                problems = json.loads(item.problems) if item.problems else []
            except (json.JSONDecodeError, TypeError):
                problems = [item.problems] if item.problems else []
            rows.append(
                {
                    "date": item.date.isoformat(),
                    "completion": item.completion_percentage,
                    "actual_hours": item.actual_hours,
                    "difficulty": item.difficulty,
                    "energy": item.energy_level,
                    "motivation": item.motivation,
                    "completed": item.completed,
                    "problems": ", ".join(problems),
                }
            )
        count = len(rows)
        return JSONResponse(
            {
                "stats": {
                    "logs": count,
                    "avg_completion": round(sum(row["completion"] for row in rows) / count, 1) if count else 0,
                    "hours_logged": round(sum(row["actual_hours"] for row in rows), 1),
                    "avg_motivation": round(sum(row["motivation"] for row in rows) / count, 1) if count else 0,
                },
                "executions": rows,
                "task_status": {
                    status: sum(task.status == status for task in tasks)
                    for status in ("pending", "in_progress", "completed", "missed", "cancelled")
                },
            }
        )


async def list_messages(request: Request):
    with SessionLocal() as db:
        return JSONResponse([_message(item) for item in get_all_messages(db)])


async def send_message(request: Request):
    payload = await _payload(request, ChatInput)
    prompt = payload.message.strip()
    if not prompt:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")
    with SessionLocal() as db:
        history = get_all_messages(db)
        save_message(db, "user", prompt)
        chat_history = [
            SystemMessage(
                content=(
                    "You are a thoughtful personal planning assistant. Help the user clarify goals, "
                    "break work into practical next steps, and respond concisely. Be honest about uncertainty."
                )
            )
        ]
        chat_history.extend(
            HumanMessage(content=item.message) if item.role == "user" else AIMessage(content=item.message)
            for item in history[-20:]
            if item.role in {"user", "assistant"}
        )
        chat_history.append(HumanMessage(content=prompt))
        try:
            response = await run_in_threadpool(get_llm().invoke, chat_history)
        except Exception as exc:
            return JSONResponse(
                {"detail": f"AI response failed. Check GROQ_API_KEY and GROQ_MODEL: {exc}"},
                status_code=503,
            )
        content = response.content if hasattr(response, "content") else response
        answer = (
            content
            if isinstance(content, str)
            else "\n".join(
                str(block.get("text", "")) if isinstance(block, dict) else str(block)
                for block in content
            )
        ).strip()
        if not answer:
            raise HTTPException(status_code=503, detail="The AI provider returned an empty response.")
        saved = save_message(db, "assistant", answer)
        return JSONResponse(_message(saved))


class ChatInput(BaseModel):
    message: str = Field(min_length=1, max_length=10000)


async def clear_messages(request: Request):
    with SessionLocal() as db:
        clear_conversation(db)
    return JSONResponse({"cleared": True})


async def create_plan(request: Request):
    payload = await _payload(request, PlanInput)
    title = payload.title.strip()
    if not title:
        raise HTTPException(status_code=400, detail="A goal is required.")
    if payload.deadline < date(payload.year, 12, 31):
        raise HTTPException(
            status_code=400,
            detail=f"The deadline must be on or after December 31 of {payload.year}.",
        )
    if not GROQ_API_KEY:
        raise HTTPException(status_code=503, detail="AI planning requires GROQ_API_KEY in your environment.")
    try:
        goal_id = await run_in_threadpool(
            generate_and_save_year,
            goal_title=title,
            description=payload.description.strip(),
            deadline=payload.deadline.isoformat(),
            year=payload.year,
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Yearly plan generation failed: {exc}") from exc
    return JSONResponse({"goal_id": goal_id})


@asynccontextmanager
async def lifespan(application):
    Base.metadata.create_all(bind=engine)
    yield


routes = [
    Route("/", home),
    Route("/api/dashboard", dashboard),
    Route("/api/goals", list_goals, methods=["GET"]),
    Route("/api/goals", create_goal, methods=["POST"]),
    Route("/api/goals/{goal_id:str}", update_goal, methods=["PUT"]),
    Route("/api/goals/{goal_id:str}", remove_goal, methods=["DELETE"]),
    Route("/api/tasks", list_tasks),
    Route("/api/tasks/{task_id:str}/execution", save_execution, methods=["POST"]),
    Route("/api/memories", list_memories),
    Route("/api/memories", create_memory, methods=["POST"]),
    Route("/api/memories/{memory_id:str}", remove_memory, methods=["DELETE"]),
    Route("/api/analytics", analytics),
    Route("/api/chat", list_messages, methods=["GET"]),
    Route("/api/chat", send_message, methods=["POST"]),
    Route("/api/chat", clear_messages, methods=["DELETE"]),
    Route("/api/plans/year", create_plan, methods=["POST"]),
    Mount("/", app=StaticFiles(directory=STATIC_DIR, html=True), name="static"),
]

app = Starlette(
    debug=False,
    routes=routes,
    lifespan=lifespan,
    exception_handlers={HTTPException: http_exception},
)
