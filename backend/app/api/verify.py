from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form, BackgroundTasks, Request
from fastapi.responses import StreamingResponse, JSONResponse
from typing import Optional, Dict, Any
import uuid
import time
import json
import asyncio
import datetime
import secrets

from app.config import settings
from app.models import (
    StartVerifyResponse,
    GithubValidateResponse,
    ReportData,
    Claim, RepoAnalysis, BehaviorAnalysis, ProblemSolvingAnalysis,
    ScoreCard, RoleFit, RedFlag, HiddenSignal, InterviewQuestion, StudentSuggestion
)
from app.middleware import get_current_user
from app.rate_limiter import limiter
from app.utils.logging import logger
from app.utils.cache import db_cache, generate_session_key
from app.services.pdf_parser import parse_resume_pdf
from app.services.github import get_repo_list
from app.services.rag import RAGEngine
from app.agents.state import AgentState
from app.agents.orchestrator import app_graph
from app.agents.base import active_sse_queues, publish_sse_event

router = APIRouter()

PIPELINE_TTL_SECONDS = 60 * 60


def _set_pipeline_status(session_id: str, status_value: str, **extra: Any) -> None:
    """Persist lightweight pipeline state so polling works without an SSE client."""
    db_cache.set(
        f"pipeline:{session_id}",
        {"status": status_value, **extra},
        expire=PIPELINE_TTL_SECONDS,
    )


def _bounded_float(value: Any, default: float, minimum: float, maximum: float) -> float:
    """Coerce model output into the bounded numeric range expected by the API."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        number = default
    return max(minimum, min(maximum, number))


# ─── BACKGROUND PIPELINE TASK ─────────────────────────────────────────────────

async def run_pipeline_task(
    session_id: str,
    resume_text: str,
    github_handle: Optional[str],
    leetcode_handle: Optional[str],
    mode: str,
    cache_key: str,
) -> None:
    """
    Asynchronously invokes the LangGraph state machine, saves results to cache,
    and notifies the SSE stream when the pipeline is complete.
    """
    logger.info("starting_pipeline_graph", session_id=session_id, mode=mode)
    start_time = time.time()

    # Build the initial AgentState with all required keys initialised
    initial_state: AgentState = {
        # ── Input ──────────────────────────────────────────────────────────
        "session_id":      session_id,
        "mode":            mode,
        "resume_text":     resume_text,
        "github_handle":   github_handle,
        "leetcode_handle": leetcode_handle,
        # ── Resume agent outputs (filled by resume_node) ───────────────────
        "candidate_name":  "",
        "skill_tree":      {},
        # ── Aggregated outputs ─────────────────────────────────────────────
        "claims":                  [],
        "skill_assessments":       [],
        "repo_analyses":           [],
        "behavior_analysis":       None,
        "problem_solving_analysis": None,
        "hidden_signals":          [],
        "red_flags":               [],
        "interview_questions":     [],
        "student_suggestions":     [],
        # ── Scorecard (partial updates merged via reduce_dict) ─────────────
        "scorecard": {
            "technical_depth": 5.0,
            "consistency":     5.0,
            "growth_velocity": 5.0,
            "communication":   5.0,
            "problem_solving": 5.0,
            "overall":         5.0,
        },
        # ── Analysis syntheses (filled by report_node) ─────────────────────
        "summary_recruiter":              "",
        "summary_technical":              "",
        "role_fit": {
            "ml_engineer":      0.0,
            "backend_sde":      0.0,
            "research":         0.0,
            "recommended_role": "Backend SDE",
        },
        "hire_confidence":              "MODERATE",
        "hire_confidence_justification": "",
        "evidence_quality_notes":        "",
        # ── Orchestration tracking ─────────────────────────────────────────
        "agent_confidences":    {},
        "agent_durations":      {},
        "inter_agent_messages": [],
        "critic_loops":         0,
        "adversarial_findings": {},
        "contradictions":       [],
        "errors":               [],
    }

    try:
        # Invoke the compiled LangGraph state machine (async)
        final_state = await app_graph.ainvoke(initial_state)

        duration_ms = int((time.time() - start_time) * 1000)

        # ── Safely extract scorecard with defaults ─────────────────────────
        sc = final_state.get("scorecard") or {}
        rf = final_state.get("role_fit") or {}

        # ── Build the ReportData Pydantic model ───────────────────────────
        report_data = ReportData(
            session_id=session_id,
            created_at=datetime.datetime.utcnow().isoformat() + "Z",
            cached=False,
            mode=mode,
            candidate_name=final_state.get("candidate_name") or "Unknown Candidate",
            hire_confidence=final_state.get("hire_confidence") or "MODERATE",
            hire_confidence_justification=final_state.get("hire_confidence_justification") or "",
            scorecard=ScoreCard(
                technical_depth=_bounded_float(sc.get("technical_depth"), 5.0, 0, 10),
                consistency=_bounded_float(sc.get("consistency"), 5.0, 0, 10),
                growth_velocity=_bounded_float(sc.get("growth_velocity"), 5.0, 0, 10),
                communication=_bounded_float(sc.get("communication"), 5.0, 0, 10),
                problem_solving=_bounded_float(sc.get("problem_solving"), 5.0, 0, 10),
                overall=_bounded_float(sc.get("overall"), 5.0, 0, 10),
            ),
            role_fit=RoleFit(
                ml_engineer=_bounded_float(rf.get("ml_engineer"), 0.0, 0, 100),
                backend_sde=_bounded_float(rf.get("backend_sde"), 0.0, 0, 100),
                research=_bounded_float(rf.get("research"), 0.0, 0, 100),
                recommended_role=rf.get("recommended_role", "Backend SDE"),
            ),
            skill_assessments=final_state.get("skill_assessments") or [],
            claims=final_state.get("claims") or [],
            repo_analyses=final_state.get("repo_analyses") or [],
            behavior_analysis=final_state.get("behavior_analysis"),
            problem_solving_analysis=final_state.get("problem_solving_analysis"),
            hidden_signals=final_state.get("hidden_signals") or [],
            red_flags=final_state.get("red_flags") or [],
            interview_questions=final_state.get("interview_questions") or [],
            student_suggestions=final_state.get("student_suggestions") or [],
            summary_recruiter=final_state.get("summary_recruiter") or "",
            summary_technical=final_state.get("summary_technical") or "",
            evidence_quality_notes=final_state.get("evidence_quality_notes") or "",
            processing_duration_ms=duration_ms,
        )

        # Persist to cache under both session_id and the content-hash key
        report_dict = report_data.model_dump()
        db_cache.set(session_id, report_dict, expire=86400)   # 24 hours
        db_cache.set(cache_key, report_dict, expire=86400)
        _set_pipeline_status(session_id, "complete")

        logger.info("pipeline_completed_successfully", session_id=session_id, duration_ms=duration_ms)
        await publish_sse_event(session_id, "pipeline_done", {
            "session_id":       session_id,
            "total_duration_ms": duration_ms,
        })

    except Exception as e:
        logger.error("pipeline_graph_execution_failed", session_id=session_id, error=str(e))
        _set_pipeline_status(session_id, "failed", error=str(e))
        await publish_sse_event(session_id, "agent_failed", {
            "agent_id": "orchestrator",
            "reason":   f"Pipeline crashed: {str(e)}",
        })


# ─── ENDPOINTS ────────────────────────────────────────────────────────────────

@router.post("/api/upload/resume")
@limiter.limit("20/hour")
async def upload_resume(
    request: Request,
    file: UploadFile = File(...),
    user: Dict[str, Any] = Depends(get_current_user),
):
    """
    Parses a PDF resume, extracts full text and section map.
    Returns a resume_id used to start the verification pipeline.
    """
    if file.content_type not in ("application/pdf", "application/octet-stream"):
        raise HTTPException(status_code=400, detail="Only PDF documents are allowed.")

    pdf_bytes = await file.read()
    if len(pdf_bytes) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File size exceeds the 10 MB limit.")

    try:
        raw_text, section_map = parse_resume_pdf(pdf_bytes)
        if not raw_text.strip():
            raise ValueError("No text could be extracted from the PDF.")

        resume_id = str(uuid.uuid4())
        # Cache resume text for 1 hour – referenced when starting the pipeline
        db_cache.set(f"resume_text:{resume_id}", raw_text, expire=3600)

        return JSONResponse(content={
            "resume_id":      resume_id,
            "extracted_text": raw_text[:2000],   # truncated preview
            "section_map":    section_map,
        })
    except Exception as e:
        logger.error("resume_upload_failed", filename=file.filename, error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to parse PDF: {str(e)}")


@router.get("/api/validate/github/{username}", response_model=GithubValidateResponse)
@limiter.limit("20/hour")
async def validate_github(
    request: Request,
    username: str,
    user: Dict[str, Any] = Depends(get_current_user),
):
    """
    Validates a GitHub username and returns basic profile stats.
    """
    repos = await get_repo_list(username)
    if not repos:
        return JSONResponse(content={"exists": False, "repo_count": 0, "top_language": None})

    langs: Dict[str, int] = {}
    for r in repos:
        lang = r.get("language")
        if lang:
            langs[lang] = langs.get(lang, 0) + 1

    top_lang = max(langs, key=langs.get) if langs else None

    return JSONResponse(content={
        "exists":       True,
        "repo_count":   len(repos),
        "top_language": top_lang,
    })


@router.post("/api/verify/start", response_model=StartVerifyResponse)
@limiter.limit("10/hour")
async def start_verification(
    request: Request,
    background_tasks: BackgroundTasks,
    resume_id: str = Form(...),
    github_handle: Optional[str] = Form(None),
    leetcode_handle: Optional[str] = Form(None),
    mode: str = Form("recruiter"),
    user: Dict[str, Any] = Depends(get_current_user),
):
    """
    Starts the asynchronous multi-agent background audit pipeline.
    Returns immediately with a session_id used to stream progress and fetch the report.
    Utilises a content-hash cache to instantly return if identical input was previously analysed.
    """
    resume_text = db_cache.get(f"resume_text:{resume_id}")
    if not resume_text:
        raise HTTPException(
            status_code=400,
            detail="Uploaded resume text has expired or the resume_id is invalid. Please re-upload."
        )

    # Sanitise optional handles
    github_handle   = (github_handle or "").strip().lstrip("@").rstrip("/") or None
    leetcode_handle = (leetcode_handle or "").strip() or None
    mode            = mode if mode in ("recruiter", "student") else "recruiter"

    session_id = str(uuid.uuid4())
    _set_pipeline_status(session_id, "processing")

    # ── Cache hit ─────────────────────────────────────────────────────────────
    cache_key     = generate_session_key(github_handle, leetcode_handle, resume_text)
    cached_report = db_cache.get(cache_key)

    if cached_report and cached_report.get("candidate_name") != "Unknown Candidate" and len(cached_report.get("claims", [])) > 0:
        cached_report["session_id"] = session_id
        cached_report["cached"]     = True
        db_cache.set(session_id, cached_report, expire=86400)
        _set_pipeline_status(session_id, "complete")
        logger.info("verify_start_cache_hit", github=github_handle, leetcode=leetcode_handle)
        return JSONResponse(content={
            "session_id":                session_id,
            "estimated_duration_seconds": 1,
        })

    # ── Start background pipeline ─────────────────────────────────────────────
    background_tasks.add_task(
        run_pipeline_task,
        session_id,
        resume_text,
        github_handle,
        leetcode_handle,
        mode,
        cache_key,
    )

    return JSONResponse(content={
        "session_id":                session_id,
        "estimated_duration_seconds": 90,
    })


@router.get("/api/verify/stream/{session_id}")
async def stream_verification(session_id: str):
    """
    Server-Sent Events (SSE) stream that delivers real-time agent events.
    Events: agent_started, agent_thought, agent_tool_call, agent_done,
            inter_agent_msg, agent_failed, pipeline_done
    """
    async def sse_generator():
        # Register an asyncio Queue for this session
        queue: asyncio.Queue = asyncio.Queue()
        active_sse_queues[session_id] = queue

        # If the pipeline already finished before the client connected, emit done immediately
        cached_report = db_cache.get(session_id)
        pipeline_status = db_cache.get(f"pipeline:{session_id}") or {}
        if cached_report:
            yield f"event: pipeline_done\ndata: {json.dumps({'session_id': session_id, 'total_duration_ms': 0})}\n\n"
            active_sse_queues.pop(session_id, None)
            return
        if pipeline_status.get("status") == "failed":
            yield f"event: agent_failed\ndata: {json.dumps({'session_id': session_id, 'agent_id': 'orchestrator', 'reason': pipeline_status.get('error', 'Pipeline failed.')})}\n\n"
            active_sse_queues.pop(session_id, None)
            return

        try:
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=120.0)
                except asyncio.TimeoutError:
                    # Keep-alive heartbeat to prevent proxy timeouts
                    yield ": heartbeat\n\n"
                    continue

                event_name = event["event"]
                event_data = json.dumps(event["data"])
                yield f"event: {event_name}\ndata: {event_data}\n\n"

                if event_name in ("pipeline_done", "agent_failed"):
                    break

        except asyncio.CancelledError:
            logger.info("sse_connection_cancelled", session_id=session_id)
        finally:
            active_sse_queues.pop(session_id, None)

    return StreamingResponse(
        sse_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control":               "no-cache",
            "X-Accel-Buffering":           "no",    # disables Nginx buffering
        },
    )


@router.get("/api/verify/report/{session_id}")
async def get_report(
    session_id: str,
    user: Dict[str, Any] = Depends(get_current_user),
):
    """
    Fetches the completed verification report.
    Returns HTTP 202 if the pipeline is still running, 200 when complete.
    """
    report = db_cache.get(session_id)
    if not report:
        pipeline_status = db_cache.get(f"pipeline:{session_id}") or {}
        if pipeline_status.get("status") == "processing" or session_id in active_sse_queues:
            return JSONResponse(status_code=202, content={"status": "processing"})
        if pipeline_status.get("status") == "failed":
            raise HTTPException(status_code=500, detail=pipeline_status.get("error", "Pipeline failed."))
        raise HTTPException(status_code=404, detail="Report session not found.")

    return report


@router.get("/api/verify/share/{session_id}")
async def share_report(
    session_id: str,
    user: Dict[str, Any] = Depends(get_current_user),
):
    """
    Generates a read-only share token valid for 7 days.
    """
    report = db_cache.get(session_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report session not found.")

    share_token = secrets.token_urlsafe(16)
    expires_at  = datetime.datetime.utcnow() + datetime.timedelta(days=7)
    db_cache.set(f"share:{share_token}", session_id, expire=7 * 86400)

    return {
        "share_url":  f"/api/report/shared/{share_token}",
        "expires_at": expires_at.isoformat() + "Z",
    }


@router.get("/api/report/shared/{share_token}")
async def get_shared_report(share_token: str):
    """
    Fetch a shared read-only report using a public share token.
    No authentication required.
    """
    session_id = db_cache.get(f"share:{share_token}")
    if not session_id:
        raise HTTPException(status_code=404, detail="Shared link is expired or invalid.")

    report = db_cache.get(session_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report content is no longer available.")

    return report
