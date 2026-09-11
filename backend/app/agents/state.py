from typing import TypedDict, List, Dict, Any, Optional, Annotated


def reduce_list(left: list, right: list) -> list:
    """Helper reducer to concatenate list updates from concurrent nodes in LangGraph."""
    l = left if left is not None else []
    r = right if right is not None else []
    return l + r


def reduce_dict(left: dict, right: dict) -> dict:
    """Helper reducer to merge dictionary updates from concurrent nodes in LangGraph."""
    l = left if left is not None else {}
    r = right if right is not None else {}
    return {**l, **r}


class AgentState(TypedDict):
    """
    Defines the shared state for the LangGraph multi-agent execution pipeline.
    All agents consume and modify aspects of this state dictionary.

    Annotated fields with reducers are safe for concurrent (parallel) node updates.
    Plain fields are only written by a single sequential node.
    """
    # ── Input fields (set by API layer before graph invocation) ──────────────
    session_id: str
    mode: str               # "recruiter" or "student"
    resume_text: str
    github_handle: Optional[str]
    leetcode_handle: Optional[str]

    # ── Resume Agent outputs ─────────────────────────────────────────────────
    candidate_name: str
    skill_tree: Dict[str, Any]

    # ── Core outputs aggregated across agents ────────────────────────────────
    claims: Annotated[List[Dict[str, Any]], reduce_list]
    skill_assessments: Annotated[List[Dict[str, Any]], reduce_list]
    repo_analyses: Annotated[List[Dict[str, Any]], reduce_list]
    behavior_analysis: Optional[Dict[str, Any]]
    problem_solving_analysis: Optional[Dict[str, Any]]
    hidden_signals: Annotated[List[Dict[str, Any]], reduce_list]
    red_flags: Annotated[List[Dict[str, Any]], reduce_list]
    interview_questions: Annotated[List[Dict[str, Any]], reduce_list]
    student_suggestions: Annotated[List[Dict[str, Any]], reduce_list]

    # ── Scorecard – Annotated so parallel agents can each update their keys ──
    scorecard: Annotated[Dict[str, float], reduce_dict]

    # ── Analysis syntheses (set by report agent) ─────────────────────────────
    summary_recruiter: str
    summary_technical: str
    role_fit: Dict[str, Any]
    hire_confidence: str        # "HIGH", "MODERATE", "LOW"
    hire_confidence_justification: str
    evidence_quality_notes: str

    # ── Inter-agent orchestration & loop tracking ─────────────────────────────
    agent_confidences: Annotated[Dict[str, float], reduce_dict]
    agent_durations: Annotated[Dict[str, int], reduce_dict]
    inter_agent_messages: Annotated[List[Dict[str, Any]], reduce_list]
    critic_loops: int
    adversarial_findings: Dict[str, Any]
    contradictions: Annotated[List[Dict[str, Any]], reduce_list]
    errors: Annotated[List[Dict[str, str]], reduce_list]
