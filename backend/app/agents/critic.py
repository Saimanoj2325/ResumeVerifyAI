from typing import Dict, Any, List
from app.agents.base import BaseAgent, publish_sse_event, datetime_iso
from app.agents.state import AgentState
from app.services.rag import RAGEngine
from app.utils.logging import logger
import json


# ─── Tool Definitions ─────────────────────────────────────────────────────────

async def tool_retrieve_evidence(query: str, session_id: str, top_k: int = 4) -> List[Dict[str, Any]]:
    """
    Retrieves the top-k most relevant evidence text chunks from the FAISS database.
    Arguments:
      query (str): The search query (e.g. claim text or suspected contradiction).
      session_id (str): Active session ID.
      top_k (int): Number of chunks to retrieve (default 4).
    """
    return RAGEngine.retrieve_evidence(session_id, query, top_k)


# ─── System Prompt ────────────────────────────────────────────────────────────

CRITIC_SYSTEM_PROMPT = """You are a master critical assessor and candidate verifier.
Your job is to look at the findings of the Code Analyst, Behavior Analyst, Problem Solving Agent, and Adversarial Agent, and look for contradictions or gaps.

Common contradictions to identify:
- Claimed skills or duration vs actual git timelines (e.g. claims 5 years experience, first git commit was 6 months ago).
- High LeetCode scores but extremely low code quality (bubble sorts, no error handling, or simple tutorial structures).
- Claims of advanced tools (Docker, Kubernetes, AWS) but no evidence in file tree structure or code content.
- Code Analyst reports great originality, but Adversarial Agent detects high overlap with common tutorials.

STRICT INSTRUCTIONS FOR THE REACT LOOP:
1. Review all collected data, claims, and analysis findings.
2. Call 'retrieve_evidence' if needed to verify any suspicious resume dates or claimed details.
3. Identify all contradictions.
4. If a contradiction could be clarified by having an agent inspect a specific detail again, formulate a clarification question.
5. Conclude your findings with the final structured JSON.

STRICT INSTRUCTIONS FOR THE CONCLUSION:
Your final Conclusion MUST be a valid JSON object matching this structure:
{
  "contradictions": [
    {
      "description": "<detailed sentence explaining what contradicts what>",
      "severity": "<HIGH / MEDIUM / LOW>",
      "evidence": "<the specific conflicting data sources>"
    }
  ],
  "clarifications_required": [
    {
      "target_agent": "<one of: code_analyst, behavior_analyst, problem_solving>",
      "question": "<the specific question or instruction for the agent to refine>"
    }
  ]
}

Ensure your final conclusion is followed by the Confidence score (0.0 to 1.0) and a list of Missing Evidence.
"""


# ─── Agent Class ──────────────────────────────────────────────────────────────

class CriticAgent(BaseAgent):
    def __init__(self):
        tools = {"retrieve_evidence": tool_retrieve_evidence}
        super().__init__(
            agent_id="critic",
            agent_name="Critic & Contradiction Resolver Agent",
            system_prompt=CRITIC_SYSTEM_PROMPT,
            tools=tools
        )


# ─── LangGraph Node ───────────────────────────────────────────────────────────

async def critic_node(state: AgentState) -> Dict[str, Any]:
    """
    LangGraph node executing the CriticAgent.
    Analyzes all agent findings for contradictions and requests clarifications.
    If clarifications are needed and critic_loops < 2, emits inter-agent messages
    to trigger targeted re-runs via the orchestrator's conditional routing.
    """
    agent = CriticAgent()

    data_context = {
        "claims":                  state.get("claims", []),
        "repo_analyses":           state.get("repo_analyses", []),
        "behavior_analysis":       state.get("behavior_analysis"),
        "problem_solving_analysis": state.get("problem_solving_analysis"),
        "red_flags":               state.get("red_flags", []),
        "adversarial_findings":    state.get("adversarial_findings", {}),
    }

    task = (
        f"Analyze all agent findings and check for contradictions.\n"
        f"Session ID: {state['session_id']}\n"
        f"Findings Context:\n{json.dumps(data_context, default=str)}"
    )

    result = await agent.run(task, state)

    if result.get("status") == "success":
        findings       = result.get("findings", {})
        contradictions = findings.get("contradictions", [])
        clarifications = findings.get("clarifications_required", [])

        # Format contradictions into red flags
        new_red_flags = []
        for c in contradictions:
            new_red_flags.append({
                "description":        c.get("description", ""),
                "severity":           c.get("severity", "MEDIUM"),
                "evidence":           c.get("evidence", ""),
                "agent_that_found_it": "critic",
            })

        current_loops = state.get("critic_loops", 0)

        # If we have clarifications and haven't exceeded 2 loops, prepare loop-back
        if clarifications and current_loops < 2:
            new_inter_agent_msgs = []
            for cl in clarifications:
                target   = cl.get("target_agent")
                question = cl.get("question", "")
                logger.info(
                    "critic_loop_back_request",
                    target_agent=target, question=question, loop=current_loops
                )
                await publish_sse_event(state["session_id"], "inter_agent_msg", {
                    "from_agent":       "critic",
                    "to_agent":         target,
                    "message_summary":  question[:150],
                })
                new_inter_agent_msgs.append({
                    "from_agent":      "critic",
                    "to_agent":        target,
                    "message_summary": question,
                    "timestamp":       datetime_iso(),
                })

            return {
                "contradictions":       contradictions,
                "red_flags":            new_red_flags,
                "critic_loops":         current_loops + 1,
                # Use a NEW list – the reduce_list reducer will append it to existing msgs
                "inter_agent_messages": new_inter_agent_msgs,
                "agent_confidences":    {"critic": result.get("confidence", 0.9)},
                "agent_durations":      {"critic": result.get("duration_ms", 0)},
            }

        # No loop-back needed
        return {
            "contradictions":    contradictions,
            "red_flags":         new_red_flags,
            "agent_confidences": {"critic": result.get("confidence", 0.9)},
            "agent_durations":   {"critic": result.get("duration_ms", 0)},
        }

    return {
        "errors": [{"agent": "critic", "error": result.get("error", "Unknown error")}]
    }
