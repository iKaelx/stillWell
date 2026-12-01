from typing import List

from pydantic import BaseModel, Field, ConfigDict
from langchain_core.prompts import ChatPromptTemplate

from agents.llm import get_llm


# ============================================================
# STRUCTURED OUTPUT
# ============================================================

class MonthlyObjective(BaseModel):

    model_config = ConfigDict(extra="forbid")

    month: str = Field(
        description="Month name"
    )

    objective: str = Field(
        description="One clear main objective for the month"
    )

    key_results: List[str] = Field(
        min_length=2,
        max_length=2,
        description="Exactly 2 measurable key results"
    )


class YearlyPlan(BaseModel):

    model_config = ConfigDict(extra="forbid")

    goal: str = Field(
        description="The main yearly goal"
    )

    objectives: List[str] = Field(
        description="Main objectives required to achieve the yearly goal"
    )

    monthly_objectives: List[MonthlyObjective] = Field(
        min_length=12,
        max_length=12,
        description="Exactly 12 monthly objectives"
    )


# ============================================================
# PROMPT
# ============================================================

YEARLY_PLANNER_PROMPT = """
You are a professional long-term planning agent.

Create a realistic 12-month roadmap for the user's yearly goal.

STRICT OUTPUT RULES:

- Return exactly one YearlyPlan object.
- Do not add any fields.
- Do not create weekly plans.
- Do not create daily plans.
- Do not include explanations outside the structured output.

The YearlyPlan contains:

1. goal
2. objectives
3. monthly_objectives

monthly_objectives MUST contain exactly 12 items.

The months MUST appear in exactly this order:

January
February
March
April
May
June
July
August
September
October
November
December

Each monthly objective MUST contain:

- exactly one objective
- exactly two key_results

Each key result must be concrete and measurable.

The roadmap must progress logically:

January:
Foundations

February:
Build on foundations

March:
Intermediate knowledge

April:
More advanced knowledge

May:
Practice and implementation

June:
Real-world project

July:
Advanced practice

August:
Advanced topics

September:
Real-world project

October:
Specialization

November:
Advanced project

December:
Final project, evaluation, and consolidation

Every month must directly contribute to the yearly goal.

Do not invent unrelated activities.

Keep objectives concise.

Return only the structured result.
"""


# ============================================================
# PROMPT
# ============================================================

prompt = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            YEARLY_PLANNER_PROMPT,
        ),
        (
            "human",
            """
YEARLY GOAL:
{goal}

DESCRIPTION:
{description}

DEADLINE:
{deadline}

Create the complete 12-month roadmap.
""",
        ),
    ]
)


# ============================================================
# VALIDATION
# ============================================================

EXPECTED_MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]


def validate_yearly_plan(
    plan: YearlyPlan,
) -> list[str]:

    errors = []

    # --------------------------------------------------------
    # Goal
    # --------------------------------------------------------

    if not plan.goal.strip():
        errors.append(
            "Yearly goal is empty."
        )

    # --------------------------------------------------------
    # Exactly 12 months
    # --------------------------------------------------------

    if len(plan.monthly_objectives) != 12:

        errors.append(
            "Expected exactly 12 monthly objectives, "
            f"got {len(plan.monthly_objectives)}."
        )

        return errors

    # --------------------------------------------------------
    # Month order
    # --------------------------------------------------------

    actual_months = [
        item.month
        for item in plan.monthly_objectives
    ]

    if actual_months != EXPECTED_MONTHS:

        errors.append(
            "Invalid month sequence.\n"
            f"Expected: {EXPECTED_MONTHS}\n"
            f"Got: {actual_months}"
        )

    # --------------------------------------------------------
    # Monthly validation
    # --------------------------------------------------------

    for month in plan.monthly_objectives:

        if not month.objective.strip():

            errors.append(
                f"{month.month} has no objective."
            )

        if len(month.key_results) != 2:

            errors.append(
                f"{month.month} must have exactly "
                f"2 key results."
            )

        for result in month.key_results:

            if not result.strip():

                errors.append(
                    f"{month.month} contains "
                    "an empty key result."
                )

    return errors


# ============================================================
# GENERATOR
# ============================================================

def generate_yearly_plan(
    goal: str,
    description: str,
    deadline: str,
) -> YearlyPlan:

    llm = get_llm()

    structured_llm = llm.with_structured_output(
        YearlyPlan
    )

    chain = prompt | structured_llm

    last_error = None

    for attempt in range(1, 4):

        try:

            plan = chain.invoke(
                {
                    "goal": goal,
                    "description": description,
                    "deadline": deadline,
                }
            )

            errors = validate_yearly_plan(
                plan
            )

            if not errors:

                return plan

            last_error = "\n".join(
                errors
            )

            print(
                f"⚠️ Yearly plan validation failed "
                f"(attempt {attempt}/3)"
            )

            for error in errors:
                print(
                    f"   - {error}"
                )

        except Exception as exc:

            last_error = str(exc)

            print(
                f"⚠️ Yearly plan generation failed "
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
        "Failed to generate a valid yearly plan "
        "after 3 attempts.\n\n"
        f"Last error:\n{last_error}"
    )