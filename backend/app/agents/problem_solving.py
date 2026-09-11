from typing import Dict, Any, List
from app.agents.base import BaseAgent
from app.agents.state import AgentState
from app.services.leetcode import (
    get_user_stats,
    get_difficulty_breakdown,
    get_submission_timeline,
    get_contest_history,
    get_topic_breakdown,
)
from app.utils.logging import logger
import json

# ─── Tool Definitions ─────────────────────────────────────────────────────────

async def tool_get_user_stats(handle: str) -> Dict[str, Any]:
    """
    Fetches generic profile details and badges list for the user.
    Arguments:
      handle (str): LeetCode username.
    """
    return await get_user_stats(handle)


async def tool_get_difficulty_breakdown(handle: str) -> Dict[str, int]:
    """
    Fetches Easy, Medium, and Hard solved counts.
    Arguments:
      handle (str): LeetCode username.
    """
    return await get_difficulty_breakdown(handle)


async def tool_get_submission_timeline(handle: str) -> Dict[str, Any]:
    """
    Fetches active years, active days, and daily submissions timestamps.
    Arguments:
      handle (str): LeetCode username.
    """
    return await get_submission_timeline(handle)


async def tool_get_contest_history(handle: str) -> Dict[str, Any]:
    """
    Fetches contest ratings and rankings history.
    Arguments:
      handle (str): LeetCode username.
    """
    return await get_contest_history(handle)


async def tool_get_topic_breakdown(handle: str) -> List[Dict[str, Any]]:
    """
    Fetches problem topics category tags distribution.
    Arguments:
      handle (str): LeetCode username.
    """
    return await get_topic_breakdown(handle)


# ─── System Prompt ────────────────────────────────────────────────────────────

PROBLEM_SOLVING_SYSTEM_PROMPT = """You are an expert DSA (Data Structures & Algorithms) coach and problem-solving auditor.
Your job is to inspect the candidate's LeetCode statistics, rating history, and categories solved to evaluate their algorithm skills.

STRICT INSTRUCTIONS FOR THE REACT LOOP:
1. You MUST first call 'get_user_stats' and 'get_difficulty_breakdown' to inspect their statistics.
2. Call 'get_submission_timeline' and 'get_contest_history' to see consistency and growth trajectories in competitive programming.
3. Call 'get_topic_breakdown' to inspect their coding topic distribution.
4. Calculate trajectory growth signals and map problem counts to job fit ratios.
5. Conclude your findings with detailed parameters. You must not conclude without querying difficulty and contest history.

STRICT INSTRUCTIONS FOR THE CONCLUSION:
Your final Conclusion MUST be a valid JSON object matching this structure:
{
  "problem_solving_analysis": {
    "total_solved": <int total solved count>,
    "easy_count": <int easy solved>,
    "medium_count": <int medium solved>,
    "hard_count": <int hard solved>,
    "hard_percentage_trajectory": <float percentage representing trajectory growth of Hard problems, e.g. 15.5>,
    "strongest_categories": ["Dynamic Programming", "Trees", "Arrays"],
    "contest_participated": <true/false depending on contest history existence>,
    "growth_signal": "<STRONG / MODERATE / STABLE / WEAK based on rating and timeline changes>",
    "role_fit_scores": {
      "ml_engineer": <float 0.0 to 10.0 representing algorithms relevance to ML>,
      "backend_sde": <float 0.0 to 10.0 representing graph/tree/design patterns solved>,
      "research": <float 0.0 to 10.0 representing math/logic/advanced complexity solved>
    }
  },
  "overall_problem_solving_score": <float 0.0 to 10.0>,
  "growth_velocity_score": <float 0.0 to 10.0>
}

Ensure your final conclusion is followed by the Confidence score (0.0 to 1.0) and a list of Missing Evidence.
"""


# ─── Agent Class ──────────────────────────────────────────────────────────────

class ProblemSolvingAgent(BaseAgent):
    def __init__(self):
        tools = {
            "get_user_stats":          tool_get_user_stats,
            "get_difficulty_breakdown": tool_get_difficulty_breakdown,
            "get_submission_timeline": tool_get_submission_timeline,
            "get_contest_history":     tool_get_contest_history,
            "get_topic_breakdown":     tool_get_topic_breakdown,
        }
        super().__init__(
            agent_id="problem_solving",
            agent_name="DSA Problem Solving Agent",
            system_prompt=PROBLEM_SOLVING_SYSTEM_PROMPT,
            tools=tools
        )


# ─── LangGraph Node ───────────────────────────────────────────────────────────

async def problem_solving_node(state: AgentState) -> Dict[str, Any]:
    """
    LangGraph node executing the ProblemSolvingAgent.
    Skipped gracefully when no LeetCode handle is provided.
    """
    leetcode_handle = state.get("leetcode_handle")
    if not leetcode_handle:
        logger.info("problem_solving_skipped_no_leetcode", session_id=state.get("session_id"))
        return {
            "problem_solving_analysis": None,
            "agent_confidences": {"problem_solving": 0.0},
        }

    agent = ProblemSolvingAgent()
    task = (
        f"Perform algorithmic capability audit for the LeetCode user '{leetcode_handle}'.\n"
        f"Evaluate total solved counts, difficulty trajectory, contest history, and topic expertise."
    )

    result = await agent.run(task, state)

    if result.get("status") == "success":
        findings = result.get("findings", {})
        analysis = findings.get("problem_solving_analysis", {})

        # Only return the scorecard keys this agent owns.
        # reduce_dict merges with other parallel agents' partial updates.
        return {
            "problem_solving_analysis": analysis,
            "scorecard": {
                "problem_solving": float(findings.get("overall_problem_solving_score", 5.0)),
                "growth_velocity":  float(findings.get("growth_velocity_score", 5.0)),
            },
            "agent_confidences": {"problem_solving": result.get("confidence", 0.8)},
            "agent_durations":   {"problem_solving": result.get("duration_ms", 0)},
        }

    return {
        "errors": [{"agent": "problem_solving", "error": result.get("error", "Unknown error")}]
    }
