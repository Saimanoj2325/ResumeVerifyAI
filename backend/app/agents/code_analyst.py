from typing import Dict, Any, List
from app.agents.base import BaseAgent
from app.agents.state import AgentState
from app.services.github import get_repo_list, get_file_tree, get_file_content, get_repo_languages
from app.services.ast_analyzer import score_complexity, detect_patterns, detect_tutorial_fingerprint
from app.utils.logging import logger
import json

# ─── Tool Definitions ─────────────────────────────────────────────────────────

async def tool_get_repo_list(username: str) -> List[Dict[str, Any]]:
    """
    Fetches the repositories belonging to the given username.
    Arguments:
      username (str): GitHub username.
    """
    return await get_repo_list(username)


async def tool_get_file_tree(username: str, repo: str) -> List[str]:
    """
    Fetches the recursive list of file paths in a repository.
    Arguments:
      username (str): GitHub username.
      repo (str): Repository name.
    """
    return await get_file_tree(username, repo)


async def tool_get_file_content(username: str, repo: str, path: str) -> str:
    """
    Fetches the content of a file in a repository.
    Arguments:
      username (str): GitHub username.
      repo (str): Repository name.
      path (str): File path.
    """
    return await get_file_content(username, repo, path)


async def tool_analyze_python_ast(file_content: str) -> Dict[str, Any]:
    """
    Runs AST analysis on Python code to retrieve cyclomatic complexity,
    pattern usage, and identify tutorial copy signs.
    Arguments:
      file_content (str): Raw python file content.
    """
    complexity = score_complexity(file_content)
    patterns   = detect_patterns(file_content)
    tutorial   = detect_tutorial_fingerprint(file_content)
    return {
        "complexity": complexity,
        "patterns":   patterns,
        "tutorial":   tutorial,
    }


# ─── System Prompt ────────────────────────────────────────────────────────────

CODE_ANALYST_SYSTEM_PROMPT = """You are an expert software engineer and code auditor.
Your job is to inspect the candidate's GitHub repositories, evaluate their coding capabilities, and assess code quality.

STRICT INSTRUCTIONS FOR THE REACT LOOP:
1. You MUST first retrieve the repository list using 'get_repo_list' for the candidate.
2. Select the top 3 repositories by star count or complexity.
3. For each of these 3 repositories:
   a. Call 'get_file_tree' to understand its structure.
   b. Identify key source files (specifically Python files if available, or config files, main index/app files).
   c. Call 'get_file_content' to read their code.
   d. If the file is Python, call 'analyze_python_ast' on its content to evaluate complexity, decorators, async calls, and tutorial footprints.
4. Synthesize your results. You must not conclude without inspecting actual code contents.

STRICT INSTRUCTIONS FOR THE CONCLUSION:
Your final Conclusion MUST be a valid JSON object matching this structure:
{
  "repo_analyses": [
    {
      "repo_name": "<name of repo>",
      "depth_score": <float 0.0 to 10.0 indicating codebase sophistication>,
      "originality_signal": "<HIGH / MEDIUM / LOW based on tutorial check>",
      "folder_structure_score": <float 0.0 to 10.0 based on tree organization>,
      "has_tests": <true/false depending on test files presence>,
      "has_proper_error_handling": <true/false depending on try-except presence>,
      "readme_quality_score": <float 0.0 to 10.0 based on explanation depth>,
      "commit_message_quality": <float 0.0 to 10.0 based on informativeness>,
      "strongest_evidence": "<detailed sentence describing outstanding code pattern or technique used>",
      "weakest_area": "<description of missing components or poor quality practices>"
    }
  ],
  "overall_technical_depth": <float 0.0 to 10.0>
}

Ensure your final conclusion is followed by the Confidence score (0.0 to 1.0) and a list of Missing Evidence.
"""


# ─── Agent Class ──────────────────────────────────────────────────────────────

class CodeAnalystAgent(BaseAgent):
    def __init__(self):
        tools = {
            "get_repo_list":      tool_get_repo_list,
            "get_file_tree":      tool_get_file_tree,
            "get_file_content":   tool_get_file_content,
            "analyze_python_ast": tool_analyze_python_ast,
        }
        super().__init__(
            agent_id="code_analyst",
            agent_name="Code Quality Analyst Agent",
            system_prompt=CODE_ANALYST_SYSTEM_PROMPT,
            tools=tools
        )


# ─── LangGraph Node ───────────────────────────────────────────────────────────

async def code_analyst_node(state: AgentState) -> Dict[str, Any]:
    """
    LangGraph node executing the CodeAnalystAgent.
    Skipped gracefully when no GitHub handle is provided.
    """
    github_handle = state.get("github_handle")
    if not github_handle:
        logger.info("code_analyst_skipped_no_github", session_id=state.get("session_id"))
        return {
            "repo_analyses":     [],
            "agent_confidences": {"code_analyst": 0.0},
        }

    agent = CodeAnalystAgent()
    task = (
        f"Perform code quality audit for the GitHub user '{github_handle}'.\n"
        f"Evaluate up to 3 top repositories. Read the source code, check for "
        f"error handling, tests, and AST parameters."
    )

    result = await agent.run(task, state)

    if result.get("status") == "success":
        findings      = result.get("findings", {})
        repo_analyses = findings.get("repo_analyses", [])

        # Only return technical_depth for this agent's scorecard contribution.
        # reduce_dict merges it with other agents' partial updates.
        return {
            "repo_analyses": repo_analyses,
            "scorecard": {
                "technical_depth": float(findings.get("overall_technical_depth", 5.0)),
            },
            "agent_confidences": {"code_analyst": result.get("confidence", 0.8)},
            "agent_durations":   {"code_analyst": result.get("duration_ms", 0)},
        }

    return {
        "errors": [{"agent": "code_analyst", "error": result.get("error", "Unknown error")}]
    }
