from typing import Dict, Any, List
from app.agents.base import BaseAgent
from app.agents.state import AgentState
from app.services.rag import RAGEngine, chunk_text
from app.utils.logging import logger
import json

# ─── Tool Definitions ─────────────────────────────────────────────────────────

async def tool_embed_and_store_resume(session_id: str, resume_text: str) -> str:
    """
    Chunks and embeds the candidate's resume text, storing it in the session's FAISS index.
    Arguments:
      session_id (str): The active session ID.
      resume_text (str): The full text of the resume.
    Returns:
      A confirmation string on success or error details.
    """
    chunks = chunk_text(resume_text, chunk_size_words=100, overlap_words=20)
    success = RAGEngine.build_and_save_index(session_id, chunks)
    if success:
        return (
            f"Successfully chunked resume into {len(chunks)} segments, "
            f"generated embeddings, and saved FAISS index for session {session_id}."
        )
    return "Error: Failed to build and save FAISS index for the resume text."


# ─── System Prompt ────────────────────────────────────────────────────────────

RESUME_SYSTEM_PROMPT = """You are a professional technical recruiter and resume analyst.
Your task is to analyze the candidate's resume text, extract technical claims, and compile a skill tree of claimed technologies.

STRICT INSTRUCTIONS FOR THE REACT LOOP:
1. You MUST first call the 'embed_and_store_resume' tool with the session_id and full resume_text. This registers the resume context in the vector database for downstream agents.
2. After observing the confirmation from the tool, formulate your final findings.

STRICT INSTRUCTIONS FOR THE CONCLUSION:
Your final Conclusion MUST be a valid JSON object matching this structure:
{
  "candidate_name": "<full name extracted from resume, e.g. John Doe>",
  "target_role": "<primary targeted role, e.g. Machine Learning Engineer or Full Stack Developer>",
  "claims": [
    {
      "id": "claim_0",
      "text": "<exact technical claim text, e.g., 'Implemented async task queues using Celery and Redis'>",
      "category": "<one of: project, skill, metric, tool, experience>",
      "implied_skills": ["Celery", "Redis", "Python", "Asynchronous Programming"],
      "verifiability": "<high, medium, or low based on specificity>",
      "specificity": "<high, medium, or low>"
    }
  ],
  "skill_tree": {
    "<Category name, e.g. Languages>": {
      "<Skill name, e.g. Python>": "<proficiency: Junior, Mid, Senior, Expert, or Unknown>"
    }
  },
  "potential_red_flags": [
    {
      "description": "<what is suspicious>",
      "severity": "<severity: HIGH, MEDIUM, or LOW>",
      "evidence": "<resume line showing this contradiction>"
    }
  ]
}

Ensure your final conclusion is followed by the Confidence score (0.0 to 1.0) and a list of Missing Evidence.
"""


# ─── Agent Class ──────────────────────────────────────────────────────────────

class ResumeAgent(BaseAgent):
    def __init__(self):
        tools = {
            "embed_and_store_resume": tool_embed_and_store_resume
        }
        super().__init__(
            agent_id="resume_agent",
            agent_name="Resume Claim Extractor Agent",
            system_prompt=RESUME_SYSTEM_PROMPT,
            tools=tools
        )


# ─── LangGraph Node ──────────────────────────────────────────────────────────

async def resume_node(state: AgentState) -> Dict[str, Any]:
    """
    LangGraph node that executes the ResumeAgent.
    Parses the resume, embeds it into FAISS, extracts claims and skill tree.
    """
    agent = ResumeAgent()
    task = (
        f"Analyze the candidate's resume and extract their details, claims, and skill tree.\n"
        f"Session ID: {state['session_id']}\n"
        f"Resume Text:\n{state['resume_text']}"
    )

    result = await agent.run(task, state)

    if result.get("status") == "success":
        findings = result.get("findings", {})

        # Build claims list with initial defaults (verdicts will be updated downstream)
        raw_claims = findings.get("claims", [])
        claims = []
        for i, c in enumerate(raw_claims):
            claims.append({
                "id": f"claim_{i}",
                "text": c.get("text", ""),
                "category": c.get("category", "skill"),
                "implied_skills": c.get("implied_skills", []),
                "verifiability": c.get("verifiability", "medium"),
                "specificity": c.get("specificity", "medium"),
                "verdict": "UNVERIFIED",      # updated by verifier/adversarial agents
                "confidence": 0.0,
                "evidence_chunk_ids": [],
                "adversarial_challenge": None,
                "final_confidence": None
            })

        # Extract initial red flags from resume
        red_flags = []
        for r in findings.get("potential_red_flags", []):
            red_flags.append({
                "description": r.get("description", ""),
                "severity": r.get("severity", "MEDIUM"),
                "evidence": r.get("evidence", ""),
                "agent_that_found_it": "resume_agent"
            })

        return {
            "candidate_name": findings.get("candidate_name", "Unknown Candidate"),
            # summary_recruiter stores the target role until report agent replaces it
            "summary_recruiter": findings.get("target_role", "Software Engineer"),
            "skill_tree": findings.get("skill_tree", {}),
            "claims": claims,
            "skill_assessments": [],
            "red_flags": red_flags,
            # Resume agent only contributes its own confidence; scorecard keys set later
            "agent_confidences": {"resume_agent": result.get("confidence", 0.8)},
            "agent_durations":   {"resume_agent": result.get("duration_ms", 0)},
        }

    # Propagate error
    return {
        "errors": [{"agent": "resume_agent", "error": result.get("error", "Unknown error")}]
    }
