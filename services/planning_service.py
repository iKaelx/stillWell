from datetime import date, timedelta
from typing import TypedDict
from uuid import uuid4

from database.database import SessionLocal
from database.models import GoalDB, TaskDB

from agents.planner import MonthlyObjective, generate_yearly_plan
from agents.monthly_planner import MonthlyPlan, generate_monthly_plan
from agents.daily_planner import generate_daily_plan
from models.task import TaskLevel, WeeklyDailyPlan, WeeklyPlan


class CalendarWeek(TypedDict):
    start: date
    end: date
    days: list[date]


# ============================================================
# DATABASE
# ============================================================

def get_session():
    return SessionLocal()


# ============================================================
# GOAL
# ============================================================

def create_goal(
    db,
    title: str,
    description: str,
    start_date: date,
    deadline: date,
):

    goal = GoalDB(
        id=str(uuid4()),
        title=title,
        description=description,
        start_date=start_date,
        deadline=deadline,
        status="active",
    )

    db.add(goal)
    db.flush()
    db.refresh(goal)

    return goal


# ============================================================
# TASK
# ============================================================

def create_task(
    db,
    *,
    goal_id: str,
    title: str,
    description: str,
    level: str,
    start_date: date,
    due_date: date,
    parent_id: str | None = None,
    estimated_hours: float = 0,
    priority: str = "medium",
):

    task = TaskDB(
        id=str(uuid4()),
        goal_id=goal_id,
        parent_id=parent_id,
        title=title,
        description=description,
        level=level,
        start_date=start_date,
        due_date=due_date,
        status="pending",
        priority=priority,
        estimated_hours=estimated_hours,
        actual_hours=0,
        completion_percentage=0,
        notes="",
    )

    db.add(task)
    db.flush()
    db.refresh(task)

    return task


# ============================================================
# DATE HELPERS
# ============================================================

def get_month_end(
    year: int,
    month: int,
) -> date:

    if month == 12:

        return date(
            year,
            12,
            31,
        )

    return (
        date(
            year,
            month + 1,
            1,
        )
        - timedelta(days=1)
    )


def get_month_weeks(
    year: int,
    month: int,
) -> list[CalendarWeek]:
    """
    Return Monday-Friday calendar weeks that overlap the month.

    The first or last week can extend outside the month; daily tasks
    are filtered to the goal month before being saved.
    """

    month_start = date(
        year,
        month,
        1,
    )

    month_end = get_month_end(
        year,
        month,
    )

    weeks = []

    first_monday = month_start - timedelta(
        days=month_start.weekday()
    )

    # --------------------------------------------------------
    # Generate complete Monday-Friday weeks
    # --------------------------------------------------------

    current_monday = first_monday

    while True:

        current_friday = (
            current_monday
            + timedelta(days=4)
        )

        # Stop when Monday is outside month
        if current_monday > month_end:

            break

        # Skip weeks whose weekdays all fall before the month.
        if current_friday >= month_start:

            days = [
                current_monday
                + timedelta(days=i)
                for i in range(5)
            ]

            weeks.append(
                CalendarWeek(
                    start=current_monday,
                    end=current_friday,
                    days=days,
                )
            )

        current_monday += timedelta(
            days=7
        )

    return weeks


# ============================================================
# SAVE DAILY PLAN
# ============================================================

def save_daily_plan(
    db,
    daily_plan,
    goal_id: str,
    parent_id: str,
):

    created = []

    day_date = date.fromisoformat(
        daily_plan.date
    )

    for task in daily_plan.tasks:

        priority = (
            task.priority.value
            if hasattr(
                task.priority,
                "value",
            )
            else str(
                task.priority
            )
        )

        db_task = create_task(
            db,
            goal_id=goal_id,
            parent_id=parent_id,
            title=task.title,
            description=task.description,
            level=TaskLevel.DAILY.value,
            start_date=day_date,
            due_date=day_date,
            estimated_hours=float(
                task.estimated_hours
            ),
            priority=priority,
        )

        created.append(
            db_task
        )

    return created


def generate_month_schedule(
    yearly_goal: str,
    monthly_objective: MonthlyObjective,
    month_number: int,
    year: int,
) -> tuple[MonthlyPlan, list[tuple[WeeklyPlan, CalendarWeek, WeeklyDailyPlan]]]:
    calendar_weeks = get_month_weeks(year, month_number)
    if len(calendar_weeks) not in (4, 5):
        raise ValueError(
            f"{monthly_objective.month} {year} has "
            f"{len(calendar_weeks)} calendar workweeks; expected 4 or 5."
        )

    monthly_plan = generate_monthly_plan(
        yearly_goal=yearly_goal,
        month=monthly_objective.month,
        objective=monthly_objective.objective,
        key_results=monthly_objective.key_results,
        weeks_count=len(calendar_weeks),
    )

    schedules = []
    for week_index, (week_plan, calendar_week) in enumerate(
        zip(monthly_plan.weeks, calendar_weeks, strict=True),
        start=1,
    ):
        weekly_tasks = [
            {
                "title": task.title,
                "description": task.description,
                "estimated_hours": float(task.estimated_hours),
                "priority": task.priority.value,
            }
            for task in week_plan.tasks
        ]
        daily_plan = generate_daily_plan(
            yearly_goal=yearly_goal,
            month=monthly_objective.month,
            week_number=week_index,
            weekly_objective=week_plan.objective,
            weekly_tasks=weekly_tasks,
            start_date=calendar_week["start"].isoformat(),
        )
        schedules.append((week_plan, calendar_week, daily_plan))

    return monthly_plan, schedules


# ============================================================
# BUILD ONE MONTH
# ============================================================

def build_month(
    db,
    goal,
    yearly_task,
    monthly_objective: MonthlyObjective,
    month_number: int,
    year: int,
    weekly_schedules: list[tuple[WeeklyPlan, CalendarWeek, WeeklyDailyPlan]],
):

    month_name = (
        monthly_objective.month
    )

    month_start = date(
        year,
        month_number,
        1,
    )

    month_end = get_month_end(
        year,
        month_number,
    )
    print()
    print(
        f"📅 {month_name}"
    )

    # ========================================================
    # MONTH TASK
    # ========================================================

    month_task = create_task(
        db,
        goal_id=goal.id,
        parent_id=yearly_task.id,
        title=month_name,
        description=(
            monthly_objective.objective
        ),
        level=TaskLevel.MONTHLY.value,
        start_date=month_start,
        due_date=month_end,
        estimated_hours=0,
    )

    for week_index, (week_plan, calendar_week, daily_plan) in enumerate(
        weekly_schedules,
        start=1,
    ):

        week_start = (
            calendar_week["start"]
        )

        week_end = (
            calendar_week["end"]
        )

        # Safety check
        if week_start.weekday() != 0:

            raise ValueError(
                f"Internal calendar error: "
                f"Week {week_index} starts on "
                f"{week_start.strftime('%A')} "
                f"instead of Monday."
            )

        print(
            f"   └── Week {week_index}"
        )

        # ====================================================
        # WEEK TASK
        # ====================================================

        weekly_hours = sum(
            float(
                task.estimated_hours
            )
            for task in week_plan.tasks
        )

        week_task = create_task(
            db,
            goal_id=goal.id,
            parent_id=month_task.id,
            title=(
                f"Week {week_index}: "
                f"{week_plan.objective}"
            ),
            description=(
                week_plan.objective
            ),
            level=TaskLevel.WEEKLY.value,
            start_date=max(week_start, month_start),
            due_date=min(week_end, month_end),
            estimated_hours=weekly_hours,
        )

        # ====================================================
        # SAVE DAILY TASKS
        # ====================================================

        for day in daily_plan.days:

            day_date = date.fromisoformat(
                day.date
            )

            # ------------------------------------------------
            # Safety checks
            # ------------------------------------------------

            if day_date < month_start:

                continue

            if day_date > month_end:

                continue

            if day_date.weekday() > 4:

                raise ValueError(
                    f"Daily planner generated "
                    f"a weekend date: "
                    f"{day_date}"
                )

            print(
                f"      └── "
                f"{day.day_name} "
                f"{day.date}"
            )

            save_daily_plan(
                db,
                daily_plan=day,
                goal_id=goal.id,
                parent_id=week_task.id,
            )

    return month_task


# ============================================================
# COMPLETE YEAR
# ============================================================

def generate_and_save_year(
    goal_title: str,
    description: str,
    deadline: str,
    year: int,
):

    db = get_session()

    try:

        # ====================================================
        # DATES
        # ====================================================

        start_date = date(
            year,
            1,
            1,
        )

        deadline_date = date.fromisoformat(
            deadline
        )
        if deadline_date < date(year, 12, 31):
            raise ValueError(
                "The deadline must be on or after December 31 of the planning year."
            )

        # ====================================================
        # YEARLY PLANNER
        # ====================================================

        print()
        print(
            "🧠 Generating yearly plan..."
        )

        yearly_plan = generate_yearly_plan(
            goal=goal_title,
            description=description,
            deadline=deadline,
        )

        print(
            "✓ Yearly plan generated"
        )

        month_schedules = []
        for month_number, monthly_objective in enumerate(
            yearly_plan.monthly_objectives,
            start=1,
        ):
            _, weekly_schedules = generate_month_schedule(
                yearly_goal=goal_title,
                monthly_objective=monthly_objective,
                month_number=month_number,
                year=year,
            )
            month_schedules.append(
                (month_number, monthly_objective, weekly_schedules)
            )

        # ====================================================
        # GOAL
        # ====================================================

        goal = create_goal(
            db,
            title=goal_title,
            description=description,
            start_date=start_date,
            deadline=deadline_date,
        )

        print(
            f"✓ Goal prepared: {goal.id}"
        )

        # ====================================================
        # YEAR TASK
        # ====================================================

        yearly_task = create_task(
            db,
            goal_id=goal.id,
            title=goal_title,
            description=description,
            level=TaskLevel.YEARLY.value,
            start_date=start_date,
            due_date=deadline_date,
            estimated_hours=0,
        )

        # ====================================================
        # MONTHS
        # ====================================================

        for month_number, monthly_objective, weekly_schedules in month_schedules:
            build_month(
                db=db,
                goal=goal,
                yearly_task=yearly_task,
                monthly_objective=(
                    monthly_objective
                ),
                month_number=month_number,
                year=year,
                weekly_schedules=weekly_schedules,
            )

        db.commit()

        # ====================================================
        # COMPLETE
        # ====================================================

        print()
        print(
            "=" * 70
        )

        print(
            "✓ COMPLETE YEAR SAVED"
        )

        print(
            f"Goal ID: {goal.id}"
        )

        print(
            "=" * 70
        )

        return goal.id

    except Exception:

        db.rollback()

        raise

    finally:

        db.close()