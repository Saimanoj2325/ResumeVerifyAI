from typing import Dict, Any, List
from app.agents.base import BaseAgent, datetime_iso
from app.agents.state import AgentState
from app.services.rag import RAGEngine
from app.utils.logging import logger
import json


# ─── Tool Definitions ─────────────────────────────────────────────────────────

async def tool_retrieve_evidence(query: str, session_id: str, top_k: int = 4) -> List[Dict[str, Any]]:
    """
    Retrieves the top-k most relevant evidence text chunks.
    Arguments:
      query (str): The search query.
      session_id (str): Active session ID.
      top_k (int): Number of chunks to retrieve (default 4).
    """
    return RAGEngine.retrieve_evidence(session_id, query, top_k)


# ─── System Prompt ────────────────────────────────────────────────────────────

REPORT_SYSTEM_PROMPT = """You are a master technical talent architect and executive report writer.
Your job is to compile, format, and synthesize all candidate information into the final report structure.

STRICT INSTRUCTIONS FOR THE REACT LOOP:
1. Call 'retrieve_evidence' if needed to select specific snippets for the skill assessments.
2. Synthesize a recruiter summary (narrative dossier style) and a technical summary.
3. Compute the final role fit percentages and compile candidate scorecards.
4. If the mode is 'student', generate highly specific actionable suggestions to improve their profile.
5. Generate highly tailored interview questions to test gaps.
6. Conclude with a final valid JSON object.

STRICT INSTRUCTIONS FOR THE CONCLUSION:
Your final Conclusion MUST be a valid JSON object matching this structure:
{
  "hire_confidence": "<HIGH / MODERATE / LOW>",
  "hire_confidence_justification": "<one line justification for the confidence rating>",
  "scorecard": {
    "technical_depth": <float 0.0 to 10.0>,
    "consistency": <float 0.0 to 10.0>,
    "growth_velocity": <float 0.0 to 10.0>,
    "communication": <float 0.0 to 10.0>,
    "problem_solving": <float 0.0 to 10.0>,
    "overall": <float 0.0 to 10.0>
  },
  "role_fit": {
    "ml_engineer": <float 0.0 to 100.0>,
    "backend_sde": <float 0.0 to 100.0>,
    "research": <float 0.0 to 100.0>,
    "recommended_role": "<e.g., Backend Software Engineer>"
  },
  "skill_assessments": [
    {
      "skill_name": "<name of skill, e.g. Python>",
      "claimed_level": "<e.g. Expert>",
      "actual_level": "<e.g. Mid>",
      "evidence_for": "<what evidence supports this skill>",
      "evidence_against": "<what evidence is missing or weak>",
      "limiting_factor": "<why this skill wasn't rated higher>"
    }
  ],
  "hidden_signals": [
    {
      "type": "<positive or negative>",
      "description": "<detailed sentence>",
      "evidence": "<the source or commit content>"
    }
  ],
  "interview_questions": [
    {
      "question": "<specific interview question targeted to candidate gaps>",
      "reasoning": "<why this question was generated based on findings>",
      "target_area": "<the specific skill/gap, e.g. Docker configuration>",
      "difficulty": "<Easy / Medium / Hard>"
    }
  ],
  "student_suggestions": [
    {
      "area": "<e.g. Code Testing>",
      "current_state": "<e.g. Code Analyst found no test files in your top repositories>",
      "specific_action": "<exact fix, e.g. 'Add a tests/ folder with pytest unit tests'>",
      "expected_impact": "<e.g. Raises your Code Quality score from 4.0 to 6.5>"
    }
  ],
  "summary_recruiter": "<detailed recruiter executive report summary paragraphs>",
  "summary_technical": "<detailed technical resume audit summary paragraphs>",
  "evidence_quality_notes": "<comments on how complete or valid the data fetched was>"
}

Ensure your final conclusion is followed by the Confidence score (0.0 to 1.0) and a list of Missing Evidence.
"""


# ─── Agent Class ──────────────────────────────────────────────────────────────

class ReportAgent(BaseAgent):
    def __init__(self):
        tools = {"retrieve_evidence": tool_retrieve_evidence}
        super().__init__(
            agent_id="report_agent",
            agent_name="Report Generator Agent",
            system_prompt=REPORT_SYSTEM_PROMPT,
            tools=tools
        )


# ─── LangGraph Node ───────────────────────────────────────────────────────────

async def report_node(state: AgentState) -> Dict[str, Any]:
    """
    LangGraph node executing the ReportAgent.
    Formats and completes the full candidate assessment dossier.
    This node runs last (after critic) and produces the final report state.
    """
    agent = ReportAgent()

    data_context = {
        "mode":                    state.get("mode"),
        "candidate_name":          state.get("candidate_name", "Unknown"),
        "claims":                  state.get("claims", []),
        "repo_analyses":           state.get("repo_analyses", []),
        "behavior_analysis":       state.get("behavior_analysis"),
        "problem_solving_analysis": state.get("problem_solving_analysis"),
        "red_flags":               state.get("red_flags", []),
        "scorecard":               state.get("scorecard", {}),
        "skill_tree":              state.get("skill_tree", {}),
        "errors":                  state.get("errors", []),
    }

    task = (
        f"Synthesize the final candidate report matching the ReportData schema.\n"
        f"Mode selected: {state.get('mode')}\n"
        f"Context details:\n{json.dumps(data_context, default=str)}"
    )

    result = await agent.run(task, state)

    if result.get("status") == "success":
        findings = result.get("findings", {})

        return {
            "hire_confidence":              findings.get("hire_confidence", "MODERATE"),
            "hire_confidence_justification": findings.get("hire_confidence_justification", ""),
            # Full scorecard override from the report agent (it synthesizes all partial updates)
            "scorecard":                    findings.get("scorecard", state.get("scorecard", {})),
            "role_fit":                     findings.get("role_fit", {
                "ml_engineer":       0.0,
                "backend_sde":       0.0,
                "research":          0.0,
                "recommended_role":  "Backend SDE",
            }),
            "skill_assessments":   findings.get("skill_assessments", []),
            "hidden_signals":      findings.get("hidden_signals", []),
            "interview_questions": findings.get("interview_questions", []),
            "student_suggestions": (
                findings.get("student_suggestions", [])
                if state.get("mode") == "student"
                else []
            ),
            "summary_recruiter":      findings.get("summary_recruiter", ""),
            "summary_technical":      findings.get("summary_technical", ""),
            "evidence_quality_notes": findings.get("evidence_quality_notes", ""),
            "agent_confidences":      {"report_agent": result.get("confidence", 0.95)},
            "agent_durations":        {"report_agent": result.get("duration_ms", 0)},
        }

    return {
        "errors": [{"agent": "report_agent", "error": result.get("error", "Unknown error")}]
    }
