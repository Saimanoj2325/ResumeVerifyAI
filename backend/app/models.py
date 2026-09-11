from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional

class Claim(BaseModel):
    id: str
    text: str
    category: str
    implied_skills: List[str] = Field(default_factory=list)
    verifiability: str
    specificity: str
    verdict: str  # VERIFIED, PARTIAL, UNVERIFIED, OVERSTATED
    confidence: float
    evidence_chunk_ids: List[str] = Field(default_factory=list)
    adversarial_challenge: Optional[str] = None
    final_confidence: Optional[float] = None

class SkillAssessment(BaseModel):
    skill_name: str
    claimed_level: str
    actual_level: str
    evidence_for: str
    evidence_against: str
    limiting_factor: str

class RepoAnalysis(BaseModel):
    repo_name: str
    depth_score: float
    originality_signal: str
    folder_structure_score: float
    has_tests: bool
    has_proper_error_handling: bool
    readme_quality_score: float
    commit_message_quality: float
    strongest_evidence: str
    weakest_area: str

class BehaviorAnalysis(BaseModel):
    consistency_index: float
    burst_detected: bool
    burst_period: Optional[str] = None
    growth_curve_direction: str
    active_weeks: int
    total_weeks: int
    collaboration_signal_strength: float
    weekly_commit_stddev: float

class ProblemSolvingAnalysis(BaseModel):
    total_solved: int
    easy_count: int
    medium_count: int
    hard_count: int
    hard_percentage_trajectory: float
    strongest_categories: List[str] = Field(default_factory=list)
    contest_participated: bool
    growth_signal: str
    role_fit_scores: Dict[str, float] = Field(default_factory=dict)

class ScoreCard(BaseModel):
    technical_depth: float = Field(ge=0, le=10)
    consistency: float = Field(ge=0, le=10)
    growth_velocity: float = Field(ge=0, le=10)
    communication: float = Field(ge=0, le=10)
    problem_solving: float = Field(ge=0, le=10)
    overall: float = Field(ge=0, le=10)

class RoleFit(BaseModel):
    ml_engineer: float = Field(ge=0, le=100)
    backend_sde: float = Field(ge=0, le=100)
    research: float = Field(ge=0, le=100)
    recommended_role: str

class RedFlag(BaseModel):
    description: str
    severity: str  # HIGH, MEDIUM, LOW
    evidence: str
    agent_that_found_it: str

class HiddenSignal(BaseModel):
    type: str  # positive, negative
    description: str
    evidence: str

class InterviewQuestion(BaseModel):
    question: str
    reasoning: str
    target_area: str
    difficulty: str

class StudentSuggestion(BaseModel):
    area: str
    current_state: str
    specific_action: str
    expected_impact: str

class ReportData(BaseModel):
    session_id: str
    created_at: str
    cached: bool
    mode: str  # recruiter or student
    candidate_name: str
    hire_confidence: str  # HIGH, MODERATE, LOW
    hire_confidence_justification: str
    scorecard: ScoreCard
    role_fit: RoleFit
    skill_assessments: List[SkillAssessment] = Field(default_factory=list)
    claims: List[Claim] = Field(default_factory=list)
    repo_analyses: List[RepoAnalysis] = Field(default_factory=list)
    behavior_analysis: Optional[BehaviorAnalysis] = None
    problem_solving_analysis: Optional[ProblemSolvingAnalysis] = None
    hidden_signals: List[HiddenSignal] = Field(default_factory=list)
    red_flags: List[RedFlag] = Field(default_factory=list)
    interview_questions: List[InterviewQuestion] = Field(default_factory=list)
    student_suggestions: List[StudentSuggestion] = Field(default_factory=list)
    summary_recruiter: str
    summary_technical: str
    evidence_quality_notes: str
    processing_duration_ms: int

# API Payload & Response Schemas
class StartVerifyRequest(BaseModel):
    github_handle: Optional[str] = None
    leetcode_handle: Optional[str] = None
    mode: str = "recruiter"

class StartVerifyResponse(BaseModel):
    session_id: str
    estimated_duration_seconds: int

class GithubValidateResponse(BaseModel):
    exists: bool
    repo_count: int
    top_language: Optional[str] = None

class HealthResponse(BaseModel):
    status: str
    version: str
    groq_quota_remaining: Optional[str] = "Normal"
