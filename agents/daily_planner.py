from datetime import date, timedelta

from pydantic import BaseModel, Field
from langchain_core.prompts import ChatPromptTemplate

from agents.llm import get_llm
from models.task import (
    WeeklyDailyPlan,
    RawDailyDay,
    RawDailyTask,
    DailyTaskPlan,
    TaskPriority,
)


# ============================================================
# CONSTANTS
# ============================================================

EXPECTED_DAY_NAMES = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
]

MAX_DAYS = 5
MAX_TASKS_PER_DAY = 3
MIN_HOURS_PER_DAY = 0.5
MAX_HOURS_PER_DAY = 4.0


# ============================================================
# STRUCTURED OUTPUT
# ============================================================

class DailyPlannerOutput(BaseModel):
    """
    Temporary LLM output model.

    We intentionally allow estimated_hours >= 0 here because
    the LLM may occasionally return 0.

    We normalize/reject invalid values ourselves before returning
    the final plan.
    """

    days: list[RawDailyDay] = Field(
        default_factory=list
    )


# ============================================================
# PROMPT
# ============================================================

DAILY_PLANNER_PROMPT = """
You are a professional daily planning agent.

Your job is to convert ONE weekly plan into a realistic
Monday-Friday daily schedule.

YEARLY GOAL:
{yearly_goal}

MONTH:
{month}

WEEK NUMBER:
{week_number}

WEEKLY OBJECTIVE:
{weekly_objective}

WEEKLY TASKS:
{weekly_tasks}

WEEK START DATE:
{start_date}

IMPORTANT:

The WEEK START DATE is always a Monday.

You MUST create exactly 5 days.

The dates MUST be exactly:

Monday    = start_date
Tuesday   = start_date + 1 day
Wednesday = start_date + 2 days
Thursday  = start_date + 3 days
Friday    = start_date + 4 days

STRICT RULES:

1. Create exactly 5 days.

2. The five days MUST be Monday, Tuesday,
   Wednesday, Thursday and Friday.

3. Use the exact dates calculated from WEEK START DATE.

4. Never create Saturday or Sunday.

5. Dates MUST be chronological.

6. Never duplicate a date.

7. Every day MUST contain at least 1 task.

8. Every day MUST contain between 1 and 3 tasks.

9. Ensure estimated_hours for each task is a positive number.

10. Each task's estimated_hours should generally be between 0.25 and 4 hours.

11. The total estimated_hours for a day should be between 0.5 and 4 hours.

13. If a weekly task is large, split it across days.

14. Do not create empty tasks.



17. Every task must directly contribute to the
    weekly objective.

18. Tasks must be specific and actionable.

19. Include practice/review when appropriate.

20. Do not invent unrelated activities.

21. Distribute the weekly workload realistically
    across the five days.

22. Do not simply copy all weekly tasks onto every day.

23. The output must contain ONLY the "days" field.

IMPORTANT JSON STRUCTURE:

days must be an ARRAY.

Each day must contain:

- date
- day_name
- tasks

Each task must contain:

- title
- estimated_hours
- priority

Example structure:

days = [
    {{
        "date": "2027-01-04",
        "day_name": "Monday",
        "tasks": [
            {{
                "title": "Study machine learning fundamentals",
                "estimated_hours": 2.0,
                "priority": "high"
            }}
        ]
    }}
]

Return only the structured result.
"""


# ============================================================
# PROMPT
# ============================================================

prompt = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            DAILY_PLANNER_PROMPT,
        ),
        (
            "human",
            """
YEARLY GOAL:
{yearly_goal}

MONTH:
{month}

WEEK NUMBER:
{week_number}

WEEKLY OBJECTIVE:
{weekly_objective}

WEEKLY TASKS:
{weekly_tasks}

WEEK START DATE:
{start_date}

Generate the Monday-Friday daily schedule.
""",
        ),
    ]
)


# ============================================================
# FORMAT WEEKLY TASKS
# ============================================================

def format_weekly_tasks(
    weekly_tasks,
) -> str:

    formatted = []

    for index, task in enumerate(
        weekly_tasks,
        start=1,
    ):

        # ----------------------------------------------------
        # Dictionary
        # ----------------------------------------------------

        if isinstance(task, dict):

            title = str(
                task.get("title", "")
            ).strip()

            description = str(
                task.get("description", "")
            ).strip()

            hours = task.get(
                "estimated_hours",
                0,
            )

            priority = task.get(
                "priority",
                "medium",
            )

            formatted.append(
                f"{index}. {title}\n"
                f"   Description: {description}\n"
                f"   Weekly hours: {hours}\n"
                f"   Priority: {priority}"
            )

        elif isinstance(task, str):
            formatted.append(
                f"{index}. {task.strip()}\n"
                "   Description: \n"
                "   Weekly hours: unspecified\n"
                "   Priority: medium"
            )

        # ----------------------------------------------------
        # Pydantic / object
        # ----------------------------------------------------

        else:

            title = str(
                getattr(
                    task,
                    "title",
                    "",
                )
            ).strip()

            description = str(
                getattr(
                    task,
                    "description",
                    "",
                )
            ).strip()

            hours = getattr(
                task,
                "estimated_hours",
                0,
            )

            priority = getattr(
                task,
                "priority",
                "medium",
            )

            if hasattr(
                priority,
                "value",
            ):
                priority = priority.value

            formatted.append(
                f"{index}. {title}\n"
                f"   Description: {description}\n"
                f"   Weekly hours: {hours}\n"
                f"   Priority: {priority}"
            )

    return "\n".join(formatted)


# ============================================================
# NORMALIZE PRIORITY
# ============================================================

def normalize_priority(
    priority,
) -> str:

    if hasattr(
        priority,
        "value",
    ):
        priority = priority.value

    priority = str(
        priority
    ).lower().strip()

    if priority not in {
        "low",
        "medium",
        "high",
    }:
        return "medium"

    return priority


# ============================================================
# NORMALIZE HOURS
# ============================================================

def normalize_hours(
    hours,
) -> float:

    try:
        hours = float(hours)
    except (
        TypeError,
        ValueError,
    ):
        return 0.0

    if hours <= 0:
        return 0.0

    # Never allow a single task above 4 hours.
    return min(
        hours,
        4.0,
    )


# ============================================================
# VALIDATE DAILY PLAN
# ============================================================

def validate_daily_plan(
    plan: WeeklyDailyPlan,
    expected_start_date: str,
) -> list[str]:

    errors = []

    # ========================================================
    # START DATE
    # ========================================================

    try:

        start = date.fromisoformat(
            expected_start_date
        )

    except ValueError:

        return [
            f"Invalid start date: "
            f"{expected_start_date}"
        ]

    # ========================================================
    # START DATE MUST BE MONDAY
    # ========================================================

    if start.weekday() != 0:

        errors.append(
            f"start_date must be a Monday. "
            f"Received {start.isoformat()} "
            f"({start.strftime('%A')})."
        )

        return errors

    # ========================================================
    # EXACTLY 5 DAYS
    # ========================================================

    if len(plan.days) != MAX_DAYS:

        errors.append(
            f"Expected exactly {MAX_DAYS} days, "
            f"got {len(plan.days)}."
        )

        return errors

    # ========================================================
    # EXPECTED DATES
    # ========================================================

    expected_dates = [
        (
            start
            + timedelta(days=i)
        ).isoformat()
        for i in range(MAX_DAYS)
    ]

    actual_dates = [
        str(day.date)
        for day in plan.days
    ]

    # ========================================================
    # DATE ORDER
    # ========================================================

    if actual_dates != expected_dates:

        errors.append(
            "Invalid daily dates.\n"
            f"Expected: {expected_dates}\n"
            f"Got: {actual_dates}"
        )

    # ========================================================
    # DUPLICATE DATES
    # ========================================================

    if (
        len(set(actual_dates))
        != len(actual_dates)
    ):

        errors.append(
            "Daily plan contains duplicate dates."
        )

    # ========================================================
    # EACH DAY
    # ========================================================

    for index, day in enumerate(
        plan.days
    ):

        expected_name = (
            EXPECTED_DAY_NAMES[index]
        )

        # ----------------------------------------------------
        # Day name
        # ----------------------------------------------------

        if day.day_name != expected_name:

            errors.append(
                f"{day.date} should be "
                f"{expected_name}, "
                f"got {day.day_name}."
            )

        # ----------------------------------------------------
        # Tasks exist
        # ----------------------------------------------------

        if not day.tasks:

            errors.append(
                f"{day.date} has no tasks."
            )

            continue

        # ----------------------------------------------------
        # Maximum tasks
        # ----------------------------------------------------

        if len(day.tasks) > MAX_TASKS_PER_DAY:

            errors.append(
                f"{day.date} has "
                f"{len(day.tasks)} tasks. "
                f"Maximum is "
                f"{MAX_TASKS_PER_DAY}."
            )

        # ----------------------------------------------------
        # Task validation
        # ----------------------------------------------------

        total_hours = 0.0

        for task_index, task in enumerate(
            day.tasks
        ):

            title = str(
                task.title
            ).strip()

            if not title:

                errors.append(
                    f"{day.date} task "
                    f"{task_index + 1} "
                    "has no title."
                )

            try:

                hours = float(
                    task.estimated_hours
                )

            except (
                TypeError,
                ValueError,
            ):

                errors.append(
                    f"{day.date} task "
                    f"{task_index + 1} "
                    "has invalid hours."
                )

                continue

            if hours < 0.25:

                errors.append(
                    f"{day.date} task "
                    f"{task_index + 1} "
                    f"has {hours:.2f} hours. "
                    "Minimum is 0.25."
                )

            if hours > 4:

                errors.append(
                    f"{day.date} task "
                    f"{task_index + 1} "
                    f"has {hours:.2f} hours. "
                    "Maximum is 4."
                )

            total_hours += hours

        # ----------------------------------------------------
        # Daily maximum
        # ----------------------------------------------------

        if total_hours > MAX_HOURS_PER_DAY:

            errors.append(
                f"{day.date} has "
                f"{total_hours:.2f} hours. "
                "Maximum is 4."
            )

        # ----------------------------------------------------
        # Daily minimum
        # ----------------------------------------------------

        if total_hours < MIN_HOURS_PER_DAY:

            errors.append(
                f"{day.date} has "
                f"{total_hours:.2f} hours. "
                "Minimum is 0.5."
            )

    return errors


# ============================================================
# CONVERT RAW PLAN TO FINAL PLAN
# ============================================================

def normalize_daily_plan(
    raw_plan: WeeklyDailyPlan,
    expected_start_date: str,
) -> WeeklyDailyPlan:

    """
    Normalize safe values.

    IMPORTANT:
    We do NOT invent missing days or tasks.

    We only normalize:
    - priority
    - numeric hours

    Validation still decides whether the final result
    is acceptable.
    """

    normalized_days = []

    for day in raw_plan.days:

        normalized_tasks = []

        for task in day.tasks:

            hours = normalize_hours(
                task.estimated_hours
            )

            normalized_tasks.append(
                RawDailyTask(
                    title=str(
                        task.title
                    ).strip(),

                    description=str(
                        task.description
                    ).strip(),

                    estimated_hours=hours,

                    priority=normalize_priority(
                        task.priority
                    ),
                )
            )

        normalized_days.append(
            RawDailyDay(
                date=str(
                    day.date
                ),

                day_name=str(
                    day.day_name
                ).strip(),

                tasks=normalized_tasks,
            )
        )

    return WeeklyDailyPlan(
        days=normalized_days
    )


# ============================================================
# GENERATE DAILY PLAN
# ============================================================

def generate_daily_plan(
    yearly_goal: str,
    month: str,
    week_number: int,
    weekly_objective: str,
    weekly_tasks,
    start_date: str,
    max_attempts: int = 3,
) -> WeeklyDailyPlan:
    if max_attempts < 1:
        raise ValueError("max_attempts must be at least 1.")

    # ========================================================
    # CHECK START DATE BEFORE CALLING LLM
    # ========================================================

    try:

        parsed_start = date.fromisoformat(
            start_date
        )

    except ValueError:

        raise ValueError(
            f"Invalid start_date: {start_date}"
        )

    if parsed_start.weekday() != 0:

        raise ValueError(
            f"start_date must be a Monday. "
            f"Received {start_date} "
            f"({parsed_start.strftime('%A')})."
        )

    # ========================================================
    # LLM
    # ========================================================

    llm = get_llm()

    structured_llm = llm.with_structured_output(
        WeeklyDailyPlan
    )

    chain = (
        prompt
        | structured_llm
    )

    formatted_tasks = (
        format_weekly_tasks(
            weekly_tasks
        )
    )

    last_errors = []

    # ========================================================
    # RETRY LOOP
    # ========================================================

    for attempt in range(
        1,
        max_attempts + 1,
    ):

        try:

            result = chain.invoke(
                {
                    "yearly_goal": yearly_goal,
                    "month": month,
                    "week_number": week_number,
                    "weekly_objective": (
                        weekly_objective
                    ),
                    "weekly_tasks": (
                        formatted_tasks
                    ),
                    "start_date": start_date,
                }
            )

        except Exception:

            # Let API/schema errors propagate.
            # These are not validation errors that can
            # be fixed by our Python validator.
            raise

        # ====================================================
        # NORMALIZE
        # ====================================================

        result = normalize_daily_plan(
            result,
            expected_start_date=start_date,
        )

        # ====================================================
        # VALIDATE
        # ====================================================

        errors = validate_daily_plan(
            result,
            expected_start_date=start_date,
        )

        # ====================================================
        # SUCCESS
        # ====================================================

        if not errors:

            return result

        # ====================================================
        # FAILED
        # ====================================================

        last_errors = errors

        print(
            f"⚠️ Daily plan validation failed "
            f"(attempt {attempt}/{max_attempts})"
        )

        for error in errors:

            print(
                f"   - {error}"
            )

        if attempt < max_attempts:

            print(
                "🔄 Retrying..."
            )

    # ========================================================
    # ALL ATTEMPTS FAILED
    # ========================================================

    raise ValueError(
        "Failed to generate a valid daily plan "
        f"after {max_attempts} attempts.\n\n"
        "Last errors:\n"
        + "\n".join(
            f"- {error}"
            for error in last_errors
        )
    )