from typing import TypedDict, Optional

from models.task import Task
from models.analysis import (
    TaskExecution,
    PerformanceAnalysis
)
from models.memory import Memory


class ConversationMessage(TypedDict):

    role: str

    content: str

    timestamp: str


class Decision(TypedDict):

    decision: str

    description: str

    related_tasks: list[str]

    approved: bool


class PersonalAgentState(TypedDict):

    # ========================================================
    # USER GOAL
    # ========================================================

    yearly_goal: str

    goal_description: str

    goal_deadline: str


    # ========================================================
    # TASK PLAN
    # ========================================================

    yearly_tasks: list[Task]

    monthly_tasks: list[Task]

    weekly_tasks: list[Task]

    daily_tasks: list[Task]


    # ========================================================
    # EXECUTION
    # ========================================================

    task_execution: list[TaskExecution]


    # ========================================================
    # ANALYSIS
    # ========================================================

    performance: Optional[PerformanceAnalysis]


    # ========================================================
    # MEMORY
    # ========================================================

    memories: list[Memory]

    relevant_memories: list[Memory]


    # ========================================================
    # CONVERSATION
    # ========================================================

    messages: list[ConversationMessage]

    current_user_message: str


    # ========================================================
    # HUMAN DECISION
    # ========================================================

    pending_decision: Optional[Decision]

    human_feedback: str


    # ========================================================
    # GRAPH CONTROL
    # ========================================================

    current_part: str

    next_action: str

    iteration: int