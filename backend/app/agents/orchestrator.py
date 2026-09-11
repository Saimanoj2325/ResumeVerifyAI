"""
ResumeVerifyAI – Multi-Agent LangGraph Orchestrator
=====================================================

Pipeline topology:
                              ┌──────────────────┐
                              │   resume_node     │  (parses PDF, embeds into FAISS)
                              └────────┬─────────┘
                    ┌─────────────────┬┴──────────────────┐
                    ↓                 ↓                    ↓
            code_analyst      behavior_analyst      problem_solving
            (if github)       (if github)           (if leetcode)
                    └─────────────────┴──────────────────┘
                                      │  (fan-in: LangGraph waits for all branches)
                              ┌───────▼──────────┐
                              │  adversarial_node │  (challenges claims)
                              └───────┬──────────┘
                              ┌───────▼──────────┐
                              │   critic_node     │  (contradiction analysis)
                              └───────┬──────────┘
                         ┌───── loop ─┘  (max 2 loops back to one verifier)
                         ↓
                    ┌────▼──────┐
                    │  report   │  → END
                    └───────────┘

LangGraph 1.x patterns used:
  - Returning a list of node-name strings from a conditional-edge function
    triggers those nodes in parallel (static fan-out).
  - Returning a single node-name string routes sequentially.
  - The third argument to add_conditional_edges is the list of valid destinations.
  - Annotated reducers in AgentState handle concurrent writes safely.
"""

from typing import Dict, Any, List, Union
from langgraph.graph import StateGraph, END
from app.agents.state import AgentState
from app.agents.resume import resume_node
from app.agents.code_analyst import code_analyst_node
from app.agents.behavior import behavior_analyst_node
from app.agents.problem_solving import problem_solving_node
from app.agents.adversarial import adversarial_node
from app.agents.critic import critic_node
from app.agents.report import report_node
from app.utils.logging import logger


# ─── ROUTING FUNCTIONS ────────────────────────────────────────────────────────

def route_after_resume(state: AgentState) -> Union[List[str], str]:
    """
    Fan-out after the resume node.

    Returns a list of node names to run in parallel. LangGraph 1.x
    interprets a list return as parallel fan-out within the same super-step.
    Falls through to 'adversarial' directly if no external handles are given.
    """
    targets: List[str] = []
    session_id = state.get("session_id")

    if state.get("github_handle"):
        targets.append("code_analyst")
        targets.append("behavior_analyst")
        logger.info("graph_routing_github_agents", session_id=session_id)
    else:
        logger.info("graph_routing_skipping_github_agents", session_id=session_id)

    if state.get("leetcode_handle"):
        targets.append("problem_solving")
        logger.info("graph_routing_leetcode_agent", session_id=session_id)
    else:
        logger.info("graph_routing_skipping_leetcode_agent", session_id=session_id)

    if targets:
        return targets

    # No external profiles → go straight to adversarial
    logger.info("graph_routing_no_external_profiles_direct_adversarial", session_id=session_id)
    return "adversarial"


def route_from_critic(state: AgentState) -> str:
    """
    Routes after the Critic node.

    If the critic requested clarification and we are under the 2-loop limit,
    pick the FIRST clarification target and loop back to it for a targeted re-run.
    After the targeted agent finishes it flows: agent → adversarial → critic again.
    Otherwise proceeds to the final report node.
    """
    current_loops = state.get("critic_loops", 0)
    messages      = state.get("inter_agent_messages", [])

    if current_loops > 0 and current_loops <= 2:
        for msg in reversed(messages):
            if msg.get("from_agent") == "critic":
                target = msg.get("to_agent")
                if target in {"code_analyst", "behavior_analyst", "problem_solving"}:
                    logger.info(
                        "graph_routing_critic_loopback",
                        target_agent=target,
                        loop_count=current_loops,
                    )
                    return target

    return "report"


# ─── BUILD STATE GRAPH ────────────────────────────────────────────────────────

workflow = StateGraph(AgentState)

# 1. Register Nodes
workflow.add_node("resume",           resume_node)
workflow.add_node("code_analyst",     code_analyst_node)
workflow.add_node("behavior_analyst", behavior_analyst_node)
workflow.add_node("problem_solving",  problem_solving_node)
workflow.add_node("adversarial",      adversarial_node)
workflow.add_node("critic",           critic_node)
workflow.add_node("report",           report_node)

# 2. Entry Point
workflow.set_entry_point("resume")

# 3. Fan-out from resume → parallel verifier agents (or directly to adversarial)
#    LangGraph 1.x: returning a list of strings from the routing function
#    schedules all named nodes to run in the next parallel super-step.
#    The third argument is the exhaustive list of all possible destinations.
workflow.add_conditional_edges(
    "resume",
    route_after_resume,
    ["code_analyst", "behavior_analyst", "problem_solving", "adversarial"],
)

# 4. All verifier nodes converge into adversarial.
#    LangGraph waits for all parallel branches before advancing.
workflow.add_edge("code_analyst",     "adversarial")
workflow.add_edge("behavior_analyst", "adversarial")
workflow.add_edge("problem_solving",  "adversarial")

# 5. Adversarial → Critic
workflow.add_edge("adversarial", "critic")

# 6. Critic: loop-back or final report
workflow.add_conditional_edges(
    "critic",
    route_from_critic,
    {
        "code_analyst":     "code_analyst",
        "behavior_analyst": "behavior_analyst",
        "problem_solving":  "problem_solving",
        "report":           "report",
    },
)

# 7. Report → END
workflow.add_edge("report", END)

# 8. Compile graph
app_graph = workflow.compile()
