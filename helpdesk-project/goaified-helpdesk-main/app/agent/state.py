from typing import Any, TypedDict


class AgentState(TypedDict, total=False):
    request_id: str
    employee_id: str
    channel: str
    raw_question: str
    question: str
    intent: str
    messages: list[Any]
    tool_calls: list[dict[str, Any]]
    tool_budget: int
    graph_steps: int
    started_at: float
    retrieved: list[dict[str, Any]]
    withheld_sections: list[str]
    citations: list[str]
    answer: str
    decisions: list[dict[str, Any]]
    blocked: bool
    block_code: str
    is_policy_answer: bool
    is_no_answer: bool
    budget_exhausted: bool
    last_model_prompt: str
