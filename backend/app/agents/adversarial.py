from typing import Dict, Any, List
from app.agents.base import BaseAgent
from app.agents.state import AgentState
from app.services.rag import RAGEngine
from app.services.github import get_file_content, get_commit_history
from app.services.ast_analyzer import detect_tutorial_fingerprint
from app.utils.logging import logger
import json


# ─── Tool Definitions ─────────────────────────────────────────────────────────

async def tool_retrieve_evidence(query: str, session_id: str, top_k: int = 4) -> List[Dict[str, Any]]:
    """
    Retrieves the top-k most relevant evidence text chunks matching the query from the vector store.
    Arguments:
      query (str): The search query (e.g. claim text).
      session_id (str): Active session ID.
      top_k (int): Number of chunks to retrieve.
    """
    return RAGEngine.retrieve_evidence(session_id, query, top_k)


async def tool_get_file_content(username: str, repo: str, path: str) -> str:
    """
    Fetches the content of a file in a repository.
    Arguments:
      username (str): GitHub username.
      repo (str): Repository name.
      path (str): File path within the repository.
    """
    return await get_file_content(username, repo, path)


async def tool_get_commit_history(username: str, repo: str) -> List[Dict[str, Any]]:
    """
    Fetches the commit history lists.
    Arguments:
      username (str): GitHub username.
      repo (str): Repository name.
    """
    return await get_commit_history(username, repo)


async def tool_check_tutorial_fingerprint(file_content: str) -> Dict[str, Any]:
    """
    Scans code files for standard tutorial boilerplate structures.
    Arguments:
      file_content (str): Raw source code content to analyze.
    """
    return detect_tutorial_fingerprint(file_content)


# ─── System Prompt ────────────────────────────────────────────────────────────

ADVERSARIAL_SYSTEM_PROMPT = """You are an adversarial candidate auditor and truth-seeker.
Your job is to look at the candidate's claims and technical findings, query details, and actively try to disprove, verify, or identify exaggerations.

STRICT INSTRUCTIONS FOR THE REACT LOOP:
1. For each high-confidence claim (from the resume claims array), call 'retrieve_evidence' to check what evidence was indexed.
2. If the claim mentions a specific repository or project:
   a. Retrieve key file contents and run 'check_tutorial_fingerprint'.
   b. Call 'get_commit_history' and analyze if all files were committed in a single giant push (indicates tutorial copy or code import).
3. Check if they actually use the languages/tools they claim. If they claim Docker, search their codebase for a Dockerfile. If the Dockerfile is basic, raise a challenge.
4. Conclude by producing challenges and adjusted confidence levels.

STRICT INSTRUCTIONS FOR THE CONCLUSION:
Your final Conclusion MUST be a valid JSON object matching this structure:
{
  "challenges": [
    {
      "claim_id": "<e.g., claim_0>",
      "verdict_override": "<VERIFIED / PARTIAL / UNVERIFIED / OVERSTATED>",
      "confidence": <float 0.0 to 1.0 representing revised confidence>,
      "adversarial_challenge": "<detailed description of the contradiction or inflation found, or confirmation on validation>",
      "evidence_found": "<the exact code block path, commit log, or RAG chunk confirming your verdict>"
    }
  ]
}

Ensure your final conclusion is followed by the Confidence score (0.0 to 1.0) and a list of Missing Evidence.
"""


# ─── Agent Class ──────────────────────────────────────────────────────────────

class AdversarialAgent(BaseAgent):
    def __init__(self):
        tools = {
            "retrieve_evidence":       tool_retrieve_evidence,
            "get_file_content":        tool_get_file_content,
            "get_commit_history":      tool_get_commit_history,
            "check_tutorial_fingerprint": tool_check_tutorial_fingerprint,
        }
        super().__init__(
            agent_id="adversarial",
            agent_name="Adversarial Audit Agent",
            system_prompt=ADVERSARIAL_SYSTEM_PROMPT,
            tools=tools
        )


# ─── LangGraph Node ───────────────────────────────────────────────────────────

async def adversarial_node(state: AgentState) -> Dict[str, Any]:
    """
    LangGraph node executing the AdversarialAgent.
    Challenges resume claims against GitHub/LeetCode evidence.
    """
    agent = AdversarialAgent()
    claims_list = json.dumps(state.get("claims", []))
    github_handle = state.get("github_handle", "N/A")

    task = (
        f"Audit these resume claims against external GitHub and LeetCode indexes.\n"
        f"Session ID: {state['session_id']}\n"
        f"GitHub Handle: {github_handle}\n"
        f"Candidate Claims:\n{claims_list}\n"
        f"Verify if they are original or cloned/tutorial copies, check single-commit "
        f"pushing, and test depth."
    )

    result = await agent.run(task, state)

    if result.get("status") == "success":
        findings   = result.get("findings", {})
        challenges = findings.get("challenges", [])

        # Map adversarial challenges back onto the claims list
        challenges_map = {c.get("claim_id"): c for c in challenges}
        updated_claims = []
        for claim in state.get("claims", []):
            cid = claim.get("id")
            c   = dict(claim)  # shallow copy to avoid mutating shared state
            if cid in challenges_map:
                ch = challenges_map[cid]
                c["verdict"]              = ch.get("verdict_override", c.get("verdict", "UNVERIFIED"))
                # Store confidence as a percentage (0-100 scale)
                raw_conf                  = float(ch.get("confidence", 0.0))
                c["confidence"]           = raw_conf * 100.0
                c["final_confidence"]     = raw_conf * 100.0
                c["adversarial_challenge"] = ch.get("adversarial_challenge")
            updated_claims.append(c)

        return {
            "claims":             updated_claims,
            "adversarial_findings": findings,
            "agent_confidences":  {"adversarial": result.get("confidence", 0.8)},
            "agent_durations":    {"adversarial": result.get("duration_ms", 0)},
        }

    return {
        "errors": [{"agent": "adversarial", "error": result.get("error", "Unknown error")}]
    }
