from pydantic import BaseModel, Field, ConfigDict
from langchain_core.prompts import ChatPromptTemplate

from agents.llm import get_llm
from models.task import WeeklyPlan


# ============================================================
# STRUCTURED OUTPUT
# ============================================================

class MonthlyPlan(BaseModel):

    model_config = ConfigDict(extra="forbid")

    weeks: list[WeeklyPlan] = Field(
        min_length=4,
        max_length=5,
        description="Four or five weekly plans, matching the calendar weeks in the month"
    )


# ============================================================
# PROMPT
# ============================================================

MONTHLY_PLANNER_PROMPT = """
You are a professional monthly planning agent.

Create a realistic plan for {weeks_count} calendar workweeks in one month.

YEARLY GOAL:
{yearly_goal}

MONTH:
{month}

MONTHLY OBJECTIVE:
{objective}

KEY RESULTS:
{key_results}

STRICT RULES:

1. Return exactly {weeks_count} weeks.

2. Each week must contain:
   - one objective
   - 3 to 6 tasks

3. Week numbers MUST be consecutive, starting at 1 and ending at {weeks_count}.

4. A task's estimated_hours means the TOTAL
   number of hours required for that task during
   the entire week.

5. Each task must require between
   0.25 and 8 hours.

6. Each week must contain between
   10 and 20 total hours.

7. NEVER exceed 20 total hours in a week.

8. Week 1:
   Focus on foundations.

9. Week 2:
   Build on Week 1.

10. Week 3:
    Focus on practice and application.

11. The final week:
    Focus on consolidation, evaluation,
    or meaningful project work.

12. Tasks must be specific and actionable.

13. Every task must directly contribute
    to the monthly objective.

14. Do not create unrelated tasks.

15. Do not create daily plans.

16. Do not add fields.

17. Do not return any extra information.

IMPORTANT:

The estimated hours are WEEKLY totals.

For example:

Task A = 4 hours
Task B = 3 hours
Task C = 3 hours

Total week = 10 hours.

Make sure the total for EVERY week
is between 10 and 20 hours.

Return only the structured result.
"""


# ============================================================
# PROMPT
# ============================================================

prompt = ChatPromptTemplate.from_template(
    MONTHLY_PLANNER_PROMPT
)


# ============================================================
# VALIDATION
# ============================================================

def validate_monthly_plan(
    plan: MonthlyPlan,
    expected_weeks: int = 4,
) -> list[str]:

    errors = []

    # --------------------------------------------------------
    # Exactly 4 weeks
    # --------------------------------------------------------

    if len(plan.weeks) != expected_weeks:

        errors.append(
            f"Expected exactly {expected_weeks} weeks, "
            f"got {len(plan.weeks)}."
        )

        return errors

    # --------------------------------------------------------
    # Validate each week
    # --------------------------------------------------------

    for index, week in enumerate(
        plan.weeks,
        start=1,
    ):

        # ----------------------------------------------------
        # Week number
        # ----------------------------------------------------

        if week.week_number != index:

            errors.append(
                f"Expected Week {index}, "
                f"got Week {week.week_number}."
            )

        # ----------------------------------------------------
        # Objective
        # ----------------------------------------------------

        if not week.objective.strip():

            errors.append(
                f"Week {index} has no objective."
            )

        # ----------------------------------------------------
        # Tasks
        # ----------------------------------------------------

        if not week.tasks:

            errors.append(
                f"Week {index} has no tasks."
            )

        if len(week.tasks) > 6:

            errors.append(
                f"Week {index} has "
                f"{len(week.tasks)} tasks. "
                "Maximum is 6."
            )

        if len(week.tasks) < 3:

            errors.append(
                f"Week {index} has "
                f"{len(week.tasks)} tasks. "
                "Minimum is 3."
            )

        # ----------------------------------------------------
        # Hours
        # ----------------------------------------------------

        total_hours = sum(
            float(task.estimated_hours)
            for task in week.tasks
        )

        if total_hours > 20:

            errors.append(
                f"Week {index} has "
                f"{total_hours:.1f} hours. "
                "Maximum is 20."
            )

        if total_hours < 10:

            errors.append(
                f"Week {index} has "
                f"{total_hours:.1f} hours. "
                "Minimum is 10."
            )

        # ----------------------------------------------------
        # Individual tasks
        # ----------------------------------------------------

        for task in week.tasks:

            hours = float(
                task.estimated_hours
            )

            if hours < 0.25:

                errors.append(
                    f"Week {index}, task "
                    f"'{task.title}' has "
                    f"{hours} hours. "
                    "Minimum is 0.25."
                )

            if hours > 8:

                errors.append(
                    f"Week {index}, task "
                    f"'{task.title}' has "
                    f"{hours} hours. "
                    "Maximum is 8."
                )

            if not task.title.strip():

                errors.append(
                    f"Week {index} has a task "
                    "with no title."
                )

    return errors


# ============================================================
# GENERATOR
# ============================================================

def generate_monthly_plan(
    yearly_goal: str,
    month: str,
    objective: str,
    key_results: list[str],
    weeks_count: int = 4,
) -> MonthlyPlan:
    if weeks_count not in (4, 5):
        raise ValueError("weeks_count must be 4 or 5.")

    llm = get_llm()

    structured_llm = llm.with_structured_output(
        MonthlyPlan
    )

    chain = prompt | structured_llm

    last_error = None

    for attempt in range(1, 4):

        try:

            result = chain.invoke(
                {
                    "yearly_goal": yearly_goal,
                    "month": month,
                    "objective": objective,
                    "key_results": "\n".join(
                        f"- {item}"
                        for item in key_results
                    ),
                    "weeks_count": weeks_count,
                }
            )

            errors = validate_monthly_plan(
                result,
                expected_weeks=weeks_count,
            )

            if not errors:

                print(
                    f"✓ Monthly plan valid "
                    f"(attempt {attempt}/3)"
                )

                return result

            last_error = "\n".join(
                errors
            )

            print(
                f"⚠️ Monthly plan validation failed "
                f"(attempt {attempt}/3)"
            )

            for error in errors:

                print(
                    f"   - {error}"
                )

        except Exception as exc:

            last_error = str(exc)

            print(
                f"⚠️ Monthly plan generation failed "
                f"(attempt {attempt}/3)"
            )

            print(
                f"   Error: {exc}"
            )

        if attempt < 3:

            print(
                "🔄 Retrying..."
            )

    raise ValueError(
        "Failed to generate a valid monthly plan "
        "after 3 attempts.\n\n"
        f"Last error:\n{last_error}"
    )