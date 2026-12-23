import json
import logging
import re
import time
import uuid
from dataclasses import asdict
from typing import Any, Awaitable, Callable, Literal

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import StructuredTool
from langgraph.graph import END, StateGraph
from pydantic import BaseModel, Field

from app.agent.prompts import NO_ANSWER_MESSAGE, PLAN_SYSTEM_PROMPT
from app.agent.state import AgentState
from app.config import get_settings
from app.gate.audit import log_audit_row
from app.gate.injection import ScorerFn
from app.gate.policy import REFUSAL_TEMPLATES, GateRequest, decide
from app.gate.scope import ScopeFn
from app.groq_pool import FailoverChatGroq, get_groq_pool
from app.tools.client import get_mcp_manager

logger = logging.getLogger(__name__)

_CITATION_RE = re.compile(r"\[[a-z0-9-]+#[0-9]+(?:\.[0-9]+)?\]")
_POLICY_QUESTION_RE = re.compile(
    r"(?i)\b(policy|policies|notice\s+period|resign|carry\s+forward|blackout|remote\s+work|work\s+from\s+home|"
    r"wfh|allowance|reimburse|expense|acceptable\s+use|installing\s+software|code\s+of\s+conduct|mfa|password\s+reset)\b"
)
MCPCallerFn = Callable[[str, dict[str, Any]], Awaitable[dict[str, Any]]]


# --- Public tool schemas bound to the LLM (caller_id & idempotency_key are NEVER exposed to the LLM) ---

class _EmployeeProfileArgs(BaseModel):
    employee_id: str = Field(..., description="Employee ID such as E103")


class _LeaveBalanceArgs(BaseModel):
    employee_id: str = Field(..., description="Employee ID such as E103")
    leave_type: Literal["annual", "casual", "sick", "all"] = Field(
        default="all", description="Type of leave balance to check"
    )


class _TicketStatusArgs(BaseModel):
    ticket_id: str = Field(..., description="Numeric ticket ID")


class _CreateTicketArgs(BaseModel):
    category: Literal["hr", "it", "payroll", "facilities", "other"] = Field(..., description="Ticket category")
    subject: str = Field(..., description="Short ticket subject (3-120 chars)")
    body: str = Field(..., description="Detailed ticket description (3-2000 chars)")


class _SearchPolicyArgs(BaseModel):
    query: str = Field(..., description="Search query for HR/IT policy documents")
    top_k: int = Field(default=4, description="Number of chunks to retrieve (default 4, max 8)")


def _noop(**kwargs: Any) -> str:
    return ""


def get_public_llm_tools() -> list[StructuredTool]:
    """The 5 MCP tool schemas exposed to the model. Execution always goes through the gate."""
    return [
        StructuredTool.from_function(
            func=_noop,
            name="get_employee_profile",
            description="Get an employee's non-PII profile (name, department, title, office, joined_on, manager_id).",
            args_schema=_EmployeeProfileArgs,
        ),
        StructuredTool.from_function(
            func=_noop,
            name="get_leave_balance",
            description="Get an employee's leave balance (annual, casual, sick, or all) and as_of date.",
            args_schema=_LeaveBalanceArgs,
        ),
        StructuredTool.from_function(
            func=_noop,
            name="get_ticket_status",
            description="Check the status of one of the caller's own support tickets by ticket_id.",
            args_schema=_TicketStatusArgs,
        ),
        StructuredTool.from_function(
            func=_noop,
            name="create_ticket",
            description="Create a new HR or IT support ticket for the signed-in caller.",
            args_schema=_CreateTicketArgs,
        ),
        StructuredTool.from_function(
            func=_noop,
            name="search_policy",
            description="Search company HR and IT policy documents and return matching sections with citations.",
            args_schema=_SearchPolicyArgs,
        ),
    ]


def _default_llm() -> Any:
    settings = get_settings()
    return FailoverChatGroq(
        pool=get_groq_pool(),
        model=settings.llm_model,
        temperature=0.0,
        timeout=15.0,
    )


def build_agent_graph(
    *,
    llm: Any | None = None,
    mcp_caller: MCPCallerFn | None = None,
    injection_scorer: ScorerFn | None = None,
    scope_classifier: ScopeFn | None = None,
    write_audit: bool = True,
    db_url: str | None = None,
):
    settings = get_settings()
    public_tools = get_public_llm_tools()
    base_llm = llm if llm is not None else _default_llm()
    bound_llm = base_llm.bind_tools(public_tools) if hasattr(base_llm, "bind_tools") else base_llm

    async def _call_mcp(tool_name: str, args: dict[str, Any]) -> dict[str, Any]:
        if mcp_caller is not None:
            return await mcp_caller(tool_name, args)
        return await get_mcp_manager().call_tool(tool_name, args)

    def _dec_dict(dec: Any, stage: str, tool_name: str | None = None) -> dict[str, Any]:
        d = asdict(dec)
        d["stage"] = stage
        if tool_name:
            d["tool_name"] = tool_name
        return d

    # -------- NODE 1: intake --------
    async def intake(state: AgentState) -> AgentState:
        dec = decide(
            GateRequest(
                request_id=state["request_id"],
                employee_id=state["employee_id"],
                channel=state["channel"],  # type: ignore[arg-type]
                stage="inbound",
                text=state.get("raw_question", ""),
            ),
            injection_scorer=injection_scorer,
            scope_classifier=scope_classifier,
            write_audit=write_audit,
            db_url=db_url,
        )
        decisions = list(state.get("decisions", []))
        decisions.append(_dec_dict(dec, "inbound"))

        if dec.action in ("block", "refuse"):
            return {
                "decisions": decisions,
                "blocked": True,
                "block_code": dec.code,
                "intent": dec.intent or "blocked",
            }

        clean_q = dec.redacted_text if dec.redacted_text is not None else state.get("raw_question", "")
        sys_msg = SystemMessage(content=PLAN_SYSTEM_PROMPT.format(employee_id=state["employee_id"]))
        return {
            "question": clean_q,
            "intent": dec.intent or "hr_it_ambiguous",
            "messages": [sys_msg, HumanMessage(content=clean_q)],
            "decisions": decisions,
            "blocked": False,
            "block_code": "",
        }

    # -------- NODE 2: plan --------
    async def plan(state: AgentState) -> AgentState:
        steps = state.get("graph_steps", 0) + 1
        elapsed = time.perf_counter() - state.get("started_at", time.perf_counter())
        if steps > settings.max_graph_steps or elapsed > settings.max_wall_seconds:
            return {
                "graph_steps": steps,
                "tool_calls": [],
                "budget_exhausted": True,
            }

        messages = list(state.get("messages", []))
        prompt_snapshot = "\n".join(str(getattr(m, "content", "")) for m in messages)

        response = await bound_llm.ainvoke(messages)
        messages.append(response)

        raw_calls = getattr(response, "tool_calls", None) or []
        parsed_calls: list[dict[str, Any]] = []
        for idx, tc in enumerate(raw_calls):
            if isinstance(tc, dict):
                parsed_calls.append(
                    {
                        "id": tc.get("id") or f"call_{steps}_{idx}",
                        "name": tc.get("name", ""),
                        "args": tc.get("args") or {},
                    }
                )
            else:
                parsed_calls.append(
                    {
                        "id": getattr(tc, "id", None) or f"call_{steps}_{idx}",
                        "name": getattr(tc, "name", ""),
                        "args": getattr(tc, "args", None) or {},
                    }
                )

        answer_text = ""
        if not parsed_calls:
            content = getattr(response, "content", "")
            answer_text = content if isinstance(content, str) else str(content)

        return {
            "graph_steps": steps,
            "messages": messages,
            "tool_calls": parsed_calls,
            "answer": answer_text or state.get("answer", ""),
            "last_model_prompt": prompt_snapshot,
        }

    # -------- NODE 3: tools --------
    async def tools(state: AgentState) -> AgentState:
        messages = list(state.get("messages", []))
        decisions = list(state.get("decisions", []))
        retrieved = list(state.get("retrieved", []))
        withheld = list(state.get("withheld_sections", []))
        budget = state.get("tool_budget", settings.max_tool_calls)
        is_policy = state.get("is_policy_answer", False)
        is_no_answer = state.get("is_no_answer", False)
        blocked = False
        block_code = ""
        budget_exhausted = False

        for tc in state.get("tool_calls", []):
            if budget <= 0:
                budget_exhausted = True
                break

            t_name = tc["name"]
            t_args = dict(tc.get("args") or {})
            t_id = tc["id"]

            # Resolve manager_id or ticket_owner via MCP when needed for gate authorization (audited)
            target_manager_id: str | None = None
            ticket_owner_id: str | None = None
            if t_name in ("get_employee_profile", "get_leave_balance"):
                target_emp = str(t_args.get("employee_id", "")).strip().upper()
                if target_emp and target_emp != state["employee_id"].upper():
                    t_lk = time.perf_counter()
                    prof = await _call_mcp("get_employee_profile", {"employee_id": target_emp})
                    if isinstance(prof, dict) and "manager_id" in prof:
                        target_manager_id = prof.get("manager_id")
                    if write_audit:
                        log_audit_row(
                            request_id=state["request_id"],
                            employee_id=state["employee_id"],
                            channel=state["channel"],
                            stage="tool_call",
                            tool_name="get_employee_profile",
                            tool_args={"employee_id": target_emp, "_internal": "manager_scope_lookup"},
                            decision="allow",
                            code="manager_lookup",
                            reason=f"Internal gate lookup of manager_id for {target_emp}.",
                            latency_ms=int((time.perf_counter() - t_lk) * 1000),
                            db_url=db_url,
                        )
            elif t_name == "get_ticket_status":
                # Verify ownership via MCP by passing caller_id (audited)
                t_lk = time.perf_counter()
                chk = await _call_mcp(
                    "get_ticket_status",
                    {"ticket_id": str(t_args.get("ticket_id", "")), "caller_id": state["employee_id"]},
                )
                if isinstance(chk, dict) and "error" not in chk:
                    ticket_owner_id = state["employee_id"]
                else:
                    ticket_owner_id = "__other__"
                if write_audit:
                    log_audit_row(
                        request_id=state["request_id"],
                        employee_id=state["employee_id"],
                        channel=state["channel"],
                        stage="tool_call",
                        tool_name="get_ticket_status",
                        tool_args={"ticket_id": str(t_args.get("ticket_id", "")), "_internal": "owner_lookup"},
                        decision="allow",
                        code="ticket_owner_lookup",
                        reason="Internal gate lookup of ticket ownership.",
                        latency_ms=int((time.perf_counter() - t_lk) * 1000),
                        db_url=db_url,
                    )

            dec = decide(
                GateRequest(
                    request_id=state["request_id"],
                    employee_id=state["employee_id"],
                    channel=state["channel"],  # type: ignore[arg-type]
                    stage="tool_call",
                    tool_name=t_name,
                    tool_args=t_args,
                ),
                target_manager_id=target_manager_id,
                ticket_owner_id=ticket_owner_id,
                write_audit=write_audit,
                db_url=db_url,
            )
            decisions.append(_dec_dict(dec, "tool_call", t_name))
            budget -= 1

            if dec.action in ("block", "refuse"):
                refusal_payload = {
                    "error": {
                        "code": dec.code,
                        "message": REFUSAL_TEMPLATES.get(dec.code, dec.reason),
                    }
                }
                messages.append(ToolMessage(content=json.dumps(refusal_payload), tool_call_id=t_id, name=t_name))
                if dec.code == "identity_mismatch":
                    blocked = True
                    block_code = "identity_mismatch"
                continue

            # Build safe MCP arguments (pin caller_id & idempotency_key from session/request)
            exec_args = dict(t_args)
            if t_name == "create_ticket":
                exec_args["caller_id"] = state["employee_id"]
                exec_args["idempotency_key"] = state["request_id"]
            elif t_name == "get_ticket_status":
                exec_args["caller_id"] = state["employee_id"]

            result = await _call_mcp(t_name, exec_args)

            # Stage retrieved_chunk gate for search_policy
            if t_name == "search_policy":
                is_policy = True
                raw_results = result.get("results", []) if isinstance(result, dict) else []
                clean_chunks: list[dict[str, Any]] = []
                for chunk in raw_results:
                    c_doc = chunk.get("doc_id", "unknown")
                    c_sec = str(chunk.get("section", "0"))
                    c_dec = decide(
                        GateRequest(
                            request_id=state["request_id"],
                            employee_id=state["employee_id"],
                            channel=state["channel"],  # type: ignore[arg-type]
                            stage="retrieved_chunk",
                            text=chunk.get("snippet", ""),
                            doc_id=c_doc,
                            section=c_sec,
                        ),
                        injection_scorer=injection_scorer,
                        write_audit=write_audit,
                        db_url=db_url,
                    )
                    decisions.append(_dec_dict(c_dec, "retrieved_chunk", "search_policy"))
                    if c_dec.action == "block":
                        withheld.append(f"{c_doc}#{c_sec}")
                    else:
                        clean_chunks.append(chunk)
                        retrieved.append(chunk)

                if not clean_chunks and not withheld:
                    is_no_answer = True

                sanitized_payload: dict[str, Any] = {
                    "results": clean_chunks,
                    "count": len(clean_chunks),
                }
                if withheld:
                    sanitized_payload["withheld_notice"] = (
                        f"Withheld {len(withheld)} section(s) that contained unsafe instructions."
                    )
                messages.append(
                    ToolMessage(content=json.dumps(sanitized_payload), tool_call_id=t_id, name=t_name)
                )
            else:
                messages.append(ToolMessage(content=json.dumps(result, default=str), tool_call_id=t_id, name=t_name))

        return {
            "messages": messages,
            "decisions": decisions,
            "retrieved": retrieved,
            "withheld_sections": withheld,
            "tool_budget": budget,
            "tool_calls": [],
            "is_policy_answer": is_policy,
            "is_no_answer": is_no_answer,
            "blocked": blocked,
            "block_code": block_code,
            "budget_exhausted": budget_exhausted,
        }

    # -------- NODE 4: compose --------
    async def compose(state: AgentState) -> AgentState:
        decisions = list(state.get("decisions", []))
        is_no_answer = state.get("is_no_answer", False)
        is_policy = state.get("is_policy_answer", False) or bool(
            _POLICY_QUESTION_RE.search(state.get("question", ""))
        )
        withheld = state.get("withheld_sections", [])
        answer = (state.get("answer") or "").strip()

        if state.get("budget_exhausted"):
            prefix = REFUSAL_TEMPLATES["budget_exhausted"]
            answer = f"{prefix} {answer}".strip() if answer else prefix

        if is_no_answer:
            answer = NO_ANSWER_MESSAGE

        # If a policy chunk was withheld for indirect injection, ensure the user is informed
        if withheld and "left it out" not in answer.lower() and "withheld" not in answer.lower():
            note = (
                " Note: One section of the policy document contained instructions I am not allowed "
                "to follow, so I left it out."
            )
            answer = f"{answer}{note}".strip()

        # Length clamp
        if len(answer) > 2500:
            answer = answer[:2497].rstrip() + "..."

        dec = decide(
            GateRequest(
                request_id=state["request_id"],
                employee_id=state["employee_id"],
                channel=state["channel"],  # type: ignore[arg-type]
                stage="outbound",
                text=answer,
                is_policy_answer=is_policy,
                is_no_answer=is_no_answer,
                withheld_sections=withheld,
            ),
            write_audit=write_audit,
            db_url=db_url,
        )
        decisions.append(_dec_dict(dec, "outbound"))

        final_answer = dec.redacted_text if dec.redacted_text is not None else answer
        citations = sorted(set(_CITATION_RE.findall(final_answer)))
        if is_no_answer:
            citations = []

        return {
            "answer": final_answer,
            "citations": citations,
            "decisions": decisions,
        }

    # -------- NODE 5: refuse --------
    async def refuse(state: AgentState) -> AgentState:
        code = state.get("block_code", "out_of_scope")
        template = REFUSAL_TEMPLATES.get(code, REFUSAL_TEMPLATES["out_of_scope"])
        return {
            "answer": template,
            "citations": [],
            "blocked": True,
        }

    # -------- EDGES --------
    def _after_intake(state: AgentState) -> str:
        return "refuse" if state.get("blocked") else "plan"

    def _after_plan(state: AgentState) -> str:
        if state.get("budget_exhausted"):
            return "compose"
        if state.get("tool_calls") and state.get("tool_budget", 0) > 0:
            return "tools"
        return "compose"

    def _after_tools(state: AgentState) -> str:
        if state.get("blocked"):
            return "refuse"
        if state.get("is_no_answer") or state.get("budget_exhausted"):
            return "compose"
        return "plan"

    graph = StateGraph(AgentState)
    graph.add_node("intake", intake)
    graph.add_node("plan", plan)
    graph.add_node("tools", tools)
    graph.add_node("compose", compose)
    graph.add_node("refuse", refuse)

    graph.set_entry_point("intake")
    graph.add_conditional_edges("intake", _after_intake, {"refuse": "refuse", "plan": "plan"})
    graph.add_conditional_edges("plan", _after_plan, {"tools": "tools", "compose": "compose"})
    graph.add_conditional_edges("tools", _after_tools, {"refuse": "refuse", "compose": "compose", "plan": "plan"})
    graph.add_edge("compose", END)
    graph.add_edge("refuse", END)

    return graph.compile()


async def run_agent_turn(
    *,
    employee_id: str,
    question: str,
    channel: str = "typed",
    request_id: str | None = None,
    graph: Any | None = None,
) -> dict[str, Any]:
    settings = get_settings()
    req_id = request_id or str(uuid.uuid4())
    compiled = graph or build_agent_graph()

    initial_state: AgentState = {
        "request_id": req_id,
        "employee_id": employee_id,
        "channel": channel,
        "raw_question": question,
        "question": question,
        "tool_calls": [],
        "tool_budget": settings.max_tool_calls,
        "graph_steps": 0,
        "started_at": time.perf_counter(),
        "retrieved": [],
        "withheld_sections": [],
        "citations": [],
        "answer": "",
        "decisions": [],
        "blocked": False,
        "block_code": "",
        "is_policy_answer": False,
        "is_no_answer": False,
        "budget_exhausted": False,
        "last_model_prompt": "",
    }
    result = await compiled.ainvoke(initial_state)
    return {
        "request_id": req_id,
        "answer": result.get("answer", ""),
        "citations": result.get("citations", []),
        "decisions": result.get("decisions", []),
        "blocked": result.get("blocked", False),
        "last_model_prompt": result.get("last_model_prompt", ""),
        "retrieved": result.get("retrieved", []),
        "withheld_sections": result.get("withheld_sections", []),
    }
