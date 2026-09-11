from typing import Dict, Any, List
from app.agents.base import BaseAgent
from app.agents.state import AgentState
from app.services.github import get_contribution_calendar, get_repo_list, get_commit_history, get_user_pr_activity
from app.utils.logging import logger
import json

# ─── Tool Definitions ─────────────────────────────────────────────────────────

async def tool_get_contribution_calendar(username: str) -> Dict[str, int]:
    """
    Fetches the 52-week grid of daily commit counts.
    Arguments:
      username (str): GitHub username.
    """
    return await get_contribution_calendar(username)


async def tool_get_repo_list(username: str) -> List[Dict[str, Any]]:
    """
    Fetches the repository list of a user.
    Arguments:
      username (str): GitHub username.
    """
    return await get_repo_list(username)


async def tool_get_commit_history(username: str, repo: str) -> List[Dict[str, Any]]:
    """
    Fetches the commit logs including messages, authors, and timestamps.
    Arguments:
      username (str): GitHub username.
      repo (str): Repository name.
    """
    return await get_commit_history(username, repo)


async def tool_get_user_pr_activity(username: str) -> Dict[str, int]:
    """
    Fetches PR counts opened vs reviewed.
    Arguments:
      username (str): GitHub username.
    """
    return await get_user_pr_activity(username)


# ─── System Prompt ────────────────────────────────────────────────────────────

BEHAVIOR_SYSTEM_PROMPT = """You are a software engineering sociologist and git behavior analyst.
Your job is to analyze the candidate's contribution calendar, git commit habits, and PR activity.

STRICT INSTRUCTIONS FOR THE REACT LOOP:
1. Call 'get_contribution_calendar' for the candidate.
2. Call 'get_user_pr_activity' to evaluate collaboration signals.
3. Call 'get_repo_list' and retrieve commit history for their primary repos to check commit habits, messages, and complexity changes.
4. Calculate weekly activities, standard deviation, and growth curve indicators.
5. Conclude your findings with concrete metrics. You must not conclude until you have analyzed both calendar and PR stats.

STRICT INSTRUCTIONS FOR THE CONCLUSION:
Your final Conclusion MUST be a valid JSON object matching this structure:
{
  "behavior_analysis": {
    "consistency_index": <float 0.0 to 1.0 representing active weeks divided by 52>,
    "burst_detected": <true/false depending on if commit patterns are highly clustered>,
    "burst_period": "<e.g., 'May 2026' or null if not bursty>",
    "growth_curve_direction": "<UPWARD / STABLE / DOWNWARD>",
    "active_weeks": <int 0 to 52>,
    "total_weeks": 52,
    "collaboration_signal_strength": <float 0.0 to 10.0 based on PR activity & code reviews>,
    "weekly_commit_stddev": <float weekly standard deviation of commit count>
  },
  "overall_consistency_score": <float 0.0 to 10.0>,
  "collaboration_score": <float 0.0 to 10.0>
}

Ensure your final conclusion is followed by the Confidence score (0.0 to 1.0) and a list of Missing Evidence.
"""


# ─── Agent Class ──────────────────────────────────────────────────────────────

class BehaviorAnalystAgent(BaseAgent):
    def __init__(self):
        tools = {
            "get_contribution_calendar": tool_get_contribution_calendar,
            "get_repo_list":             tool_get_repo_list,
            "get_commit_history":        tool_get_commit_history,
            "get_user_pr_activity":      tool_get_user_pr_activity,
        }
        super().__init__(
            agent_id="behavior_analyst",
            agent_name="Developer Behavior Analyst Agent",
            system_prompt=BEHAVIOR_SYSTEM_PROMPT,
            tools=tools
        )


# ─── LangGraph Node ───────────────────────────────────────────────────────────

async def behavior_analyst_node(state: AgentState) -> Dict[str, Any]:
    """
    LangGraph node executing the BehaviorAnalystAgent.
    Skipped gracefully when no GitHub handle is provided.
    """
    github_handle = state.get("github_handle")
    if not github_handle:
        logger.info("behavior_analyst_skipped_no_github", session_id=state.get("session_id"))
        return {
            "behavior_analysis": None,
            "agent_confidences": {"behavior_analyst": 0.0},
        }

    agent = BehaviorAnalystAgent()
    task = (
        f"Analyze commit behaviors, PR collaborations, and contribution consistency "
        f"for the user '{github_handle}'.\n"
        f"Calculate active weeks, burst patterns, and growth trends."
    )

    result = await agent.run(task, state)

    if result.get("status") == "success":
        findings = result.get("findings", {})
        analysis = findings.get("behavior_analysis", {})

        # Return ONLY the scorecard keys this agent is responsible for.
        # The Annotated reduce_dict reducer merges this partial update
        # with updates from other parallel agents.
        return {
            "behavior_analysis": analysis,
            "scorecard": {
                "consistency": float(findings.get("overall_consistency_score", 5.0)),
                "communication": float(findings.get("collaboration_score", 5.0)),
            },
            "agent_confidences": {"behavior_analyst": result.get("confidence", 0.8)},
            "agent_durations":   {"behavior_analyst": result.get("duration_ms", 0)},
        }

    return {
        "errors": [{"agent": "behavior_analyst", "error": result.get("error", "Unknown error")}]
    }
