import React, { useMemo, useState } from "react";
import { useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import api from "../utils/api";
import { 
  Radar, RadarChart, PolarGrid, PolarAngleAxis, PolarRadiusAxis, 
  ResponsiveContainer
} from "recharts";
import { 
  Share2, Download, Printer, CheckCircle, AlertTriangle, AlertCircle,
  BookOpen, Code2, Award, ChevronDown, ChevronUp
} from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";

const numeric = (value, fallback = 0) => {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : fallback;
};

const listOrEmpty = (value) => (Array.isArray(value) ? value : []);

const confidencePercent = (value) => {
  const parsed = numeric(value);
  return Math.max(0, Math.min(100, parsed <= 1 ? parsed * 100 : parsed));
};

function normalizeReport(value) {
  const raw = value || {};
  const scorecard = raw.scorecard || {};
  const roleFit = raw.role_fit || {};

  return {
    ...raw,
    candidate_name: raw.candidate_name || "Candidate report",
    mode: raw.mode || "recruiter",
    hire_confidence: raw.hire_confidence || "MODERATE",
    hire_confidence_justification: raw.hire_confidence_justification || "Confidence is limited by the evidence available for this session.",
    scorecard: {
      technical_depth: numeric(scorecard.technical_depth, 0),
      consistency: numeric(scorecard.consistency, 0),
      growth_velocity: numeric(scorecard.growth_velocity, 0),
      communication: numeric(scorecard.communication, 0),
      problem_solving: numeric(scorecard.problem_solving, 0),
      overall: numeric(scorecard.overall, 0),
    },
    role_fit: {
      ml_engineer: numeric(roleFit.ml_engineer, 0),
      backend_sde: numeric(roleFit.backend_sde, 0),
      research: numeric(roleFit.research, 0),
      recommended_role: roleFit.recommended_role || "Not enough evidence to recommend a role",
    },
    skill_assessments: listOrEmpty(raw.skill_assessments),
    claims: listOrEmpty(raw.claims).map((claim, index) => ({
      ...claim,
      id: claim.id || `claim-${index}`,
      text: claim.text || "Unspecified technical claim",
      confidence: confidencePercent(claim.confidence),
      evidence_chunk_ids: listOrEmpty(claim.evidence_chunk_ids),
    })),
    repo_analyses: listOrEmpty(raw.repo_analyses).map((repo) => ({
      ...repo,
      depth_score: numeric(repo.depth_score),
      folder_structure_score: numeric(repo.folder_structure_score),
      readme_quality_score: numeric(repo.readme_quality_score),
      repo_name: repo.repo_name || "Unnamed repository",
    })),
    behavior_analysis: raw.behavior_analysis
      ? {
          ...raw.behavior_analysis,
          consistency_index: numeric(raw.behavior_analysis.consistency_index),
          active_weeks: numeric(raw.behavior_analysis.active_weeks),
          total_weeks: numeric(raw.behavior_analysis.total_weeks),
          burst_detected: Boolean(raw.behavior_analysis.burst_detected),
        }
      : null,
    problem_solving_analysis: raw.problem_solving_analysis
      ? {
          ...raw.problem_solving_analysis,
          total_solved: numeric(raw.problem_solving_analysis.total_solved),
          easy_count: numeric(raw.problem_solving_analysis.easy_count),
          medium_count: numeric(raw.problem_solving_analysis.medium_count),
          hard_count: numeric(raw.problem_solving_analysis.hard_count),
          strongest_categories: listOrEmpty(raw.problem_solving_analysis.strongest_categories),
        }
      : null,
    hidden_signals: listOrEmpty(raw.hidden_signals),
    red_flags: listOrEmpty(raw.red_flags),
    interview_questions: listOrEmpty(raw.interview_questions),
    student_suggestions: listOrEmpty(raw.student_suggestions),
  };
}

export default function ReportPage() {
  const { sessionId, shareToken } = useParams();
  const [activeTab, setActiveTab] = useState("recruiter");
  const [copiedShare, setCopiedShare] = useState(false);
  const [isSharing, setIsSharing] = useState(false);
  
  // Track expanded cards
  const [expandedClaims, setExpandedClaims] = useState({});
  const [expandedQuestions, setExpandedQuestions] = useState({});

  // Query report data using react-query
  const { data: rawReport, isLoading, isError, error } = useQuery({
    queryKey: ["report", sessionId, shareToken],
    queryFn: async () => {
      if (shareToken) {
        // Public endpoint, no auth required
        const resp = await api.get(`/api/report/shared/${shareToken}`);
        return resp.data;
      } else {
        // Authenticated session endpoint
        const resp = await api.get(`/api/verify/report/${sessionId}`);
        return resp.data;
      }
    },
    refetchInterval: (query) => {
      // If backend returned 202, refetch every 3 seconds until complete
      if (query?.state?.data?.status === "processing" || query?.state?.error?.status === 202) {
        return 3000;
      }
      return false;
    },
    retry: 3
  });
  const report = useMemo(() => normalizeReport(rawReport), [rawReport]);

  // Share report link handler
  const handleShare = async () => {
    if (shareToken) {
      // Already on share page, just copy current URL
      navigator.clipboard.writeText(window.location.href);
      setCopiedShare(true);
      setTimeout(() => setCopiedShare(false), 2000);
      return;
    }

    setIsSharing(true);
    try {
      const resp = await api.get(`/api/verify/share/${sessionId}`);
      const shareUrl = `${window.location.origin}/shared/${resp.data.share_url.split("/").pop()}`;
      navigator.clipboard.writeText(shareUrl);
      setCopiedShare(true);
      setTimeout(() => setCopiedShare(false), 2000);
    } catch (err) {
      console.error("Failed to generate share URL:", err);
    } finally {
      setIsSharing(false);
    }
  };

  const handleExport = () => {
    const blob = new Blob([JSON.stringify(rawReport || report, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `resumeverify-${sessionId || shareToken || "report"}.json`;
    link.click();
    URL.revokeObjectURL(url);
  };

  // Toggles for accordions
  const toggleClaim = (id) => {
    setExpandedClaims((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  const toggleQuestion = (idx) => {
    setExpandedQuestions((prev) => ({ ...prev, [idx]: !prev[idx] }));
  };

  // Skeleton Loader for dossier styling
  if (isLoading || (report && report.status === "processing")) {
    return (
      <div className="min-h-screen w-full p-4 md:p-8 flex flex-col space-y-8 tech-grid">
        <div className="aurora-mesh" />
        <div className="relative z-10 max-w-6xl w-full mx-auto flex flex-col space-y-6">
          {/* Top Bar Skeleton */}
          <div className="glass-panel p-6 rounded-xl flex items-center justify-between border border-border-default">
            <div className="space-y-2">
              <div className="h-6 w-48 shimmer-bg rounded" />
              <div className="h-4 w-32 shimmer-bg rounded" />
            </div>
            <div className="h-10 w-24 shimmer-bg rounded-lg" />
          </div>
          {/* Main layout grid skeleton */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
            <div className="lg:col-span-2 h-[400px] glass-panel p-6 rounded-xl shimmer-bg" />
            <div className="h-[400px] glass-panel p-6 rounded-xl shimmer-bg" />
          </div>
        </div>
      </div>
    );
  }

  if (isError) {
    return (
      <div className="min-h-screen w-full flex items-center justify-center p-4 tech-grid">
        <div className="aurora-mesh" />
        <div className="relative z-10 glass-panel p-8 rounded-2xl max-w-md w-full border border-error/20 bg-error/5 text-center flex flex-col items-center space-y-4">
          <AlertCircle className="h-12 w-12 text-error" />
          <h3 className="text-lg font-bold text-text-primary">Failed to load dossier</h3>
          <p className="text-text-secondary text-xs">{error?.message || "Report could not be retrieved."}</p>
        </div>
      </div>
    );
  }

  // Format data for Recharts Radar
  const radarData = [
    { subject: "Technical Depth", value: report.scorecard.technical_depth },
    { subject: "Consistency", value: report.scorecard.consistency },
    { subject: "Growth Velocity", value: report.scorecard.growth_velocity },
    { subject: "Communication", value: report.scorecard.communication },
    { subject: "Problem Solving", value: report.scorecard.problem_solving },
  ];

  // Helper colors for levels
  const getLevelColor = (level) => {
    switch (level?.toLowerCase()) {
      case "expert": return "bg-success/15 border-success/30 text-success";
      case "senior": return "bg-accent-purple/15 border-accent-purple/30 text-accent-purple-light";
      case "mid": return "bg-warning/15 border-warning/30 text-warning";
      case "junior": return "bg-text-muted border-border-default text-text-secondary";
      default: return "bg-bg-primary text-text-muted";
    }
  };

  const getVerdictColor = (verdict) => {
    switch (verdict) {
      case "VERIFIED": return "bg-success/15 border-success/30 text-success";
      case "PARTIAL": return "bg-warning/15 border-warning/30 text-warning";
      case "UNVERIFIED": return "bg-error/15 border-error/30 text-error";
      case "OVERSTATED": return "bg-error/25 border-error/40 text-error font-bold";
      default: return "bg-bg-primary text-text-muted";
    }
  };

  const getConfidenceBadgeColor = (conf) => {
    if (conf === "HIGH") return "bg-success/15 border-success/30 text-success glow-success";
    if (conf === "MODERATE") return "bg-warning/15 border-warning/30 text-warning glow-warning";
    return "bg-error/15 border-error/30 text-error glow-error";
  };

  return (
    <div className="relative min-h-screen w-full flex flex-col p-4 md:p-8 overflow-hidden tech-grid pb-24">
      {/* Background aurora meshes */}
      <div className="aurora-mesh" />

      <div className="relative z-10 max-w-6xl w-full mx-auto flex flex-col space-y-8">
        
        {/* TOP DOSSIER HEADER */}
        <div className="glass-panel p-6 rounded-2xl flex flex-col md:flex-row items-start md:items-center justify-between gap-6 border border-border-default">
          <div className="text-left space-y-1">
            <div className="flex items-center space-x-2">
              <h1 className="text-2xl font-bold text-text-primary">{report.candidate_name}</h1>
              <span className="px-2 py-0.5 rounded border border-border-default bg-bg-primary text-[9px] font-bold text-text-secondary uppercase tracking-wider">
                {report.mode}
              </span>
              {report.cached && (
                <span className="px-2 py-0.5 rounded border border-success/30 bg-success/10 text-[9px] font-bold text-success uppercase tracking-wider">
                  CACHED RESULT
                </span>
              )}
            </div>
            <p className="text-text-secondary text-sm">
              Role Focus: <span className="text-text-primary font-semibold">{report.role_fit.recommended_role}</span>
            </p>
          </div>

          {/* Verdict Confidence score */}
          <div className="flex flex-wrap items-center gap-4">
            <div className="flex items-center space-x-3 text-left">
              <span className={`px-3 py-1.5 rounded-lg border text-xs font-bold ${getConfidenceBadgeColor(report.hire_confidence)}`}>
                {report.hire_confidence} HIRE CONFIDENCE
              </span>
              <p className="text-xs text-text-secondary max-w-[250px] leading-snug">
                {report.hire_confidence_justification}
              </p>
            </div>

            {/* Action buttons */}
            <div className="flex items-center space-x-2">
              <button
                onClick={handleShare}
                disabled={isSharing}
                className="p-2.5 rounded-lg border border-border-default bg-bg-primary text-text-secondary hover:text-accent-purple-light hover:border-accent-purple/30 transition-all flex items-center space-x-2 text-xs font-semibold"
              >
                <Share2 className="h-4 w-4" />
                <span>{copiedShare ? "Copied Link!" : "Share"}</span>
              </button>
              <button
                onClick={handleExport}
                className="p-2.5 rounded-lg border border-border-default bg-bg-primary text-text-secondary hover:text-accent-purple-light hover:border-accent-purple/30 transition-all flex items-center space-x-2 text-xs font-semibold"
                title="Download report data as JSON"
              >
                <Download className="h-4 w-4" />
                <span className="hidden sm:inline">Export</span>
              </button>
              <button
                onClick={() => window.print()}
                className="p-2.5 rounded-lg border border-border-default bg-bg-primary text-text-secondary hover:text-accent-purple-light hover:border-accent-purple/30 transition-all flex items-center space-x-2 text-xs font-semibold"
                title="Print this report"
              >
                <Printer className="h-4 w-4" />
                <span className="hidden sm:inline">Print</span>
              </button>
            </div>
          </div>
        </div>

        {/* NAVIGATION TABS */}
        <div className="flex border-b border-border-default">
          <button
            onClick={() => setActiveTab("recruiter")}
            className={`py-3 px-6 text-xs font-bold uppercase tracking-wider border-b-2 transition-all ${
              activeTab === "recruiter"
                ? "border-accent-purple text-accent-purple-light"
                : "border-transparent text-text-secondary hover:text-text-primary"
            }`}
          >
            Recruiter Dossier
          </button>
          <button
            onClick={() => setActiveTab("technical")}
            className={`py-3 px-6 text-xs font-bold uppercase tracking-wider border-b-2 transition-all ${
              activeTab === "technical"
                ? "border-accent-purple text-accent-purple-light"
                : "border-transparent text-text-secondary hover:text-text-primary"
            }`}
          >
            Technical Evidence
          </button>
        </div>

        {/* TABS CONTENT */}
        <AnimatePresence mode="wait">
          {activeTab === "recruiter" ? (
            <motion.div
              key="recruiter"
              initial={{ opacity: 0, y: 15 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -15 }}
              transition={{ duration: 0.3 }}
              className="grid grid-cols-1 lg:grid-cols-3 gap-8 text-left"
            >
              {/* Left Column: Radar Chart & Role Fit */}
              <div className="lg:col-span-1 flex flex-col space-y-8">
                
                {/* Score Radar */}
                <div className="glass-panel p-6 rounded-2xl border border-border-default flex flex-col space-y-4">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-text-secondary">Capability Dimensions</h3>
                  <div className="h-[250px] w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <RadarChart cx="50%" cy="50%" outerRadius="70%" data={radarData}>
                        <PolarGrid stroke="#181A2B" />
                        <PolarAngleAxis dataKey="subject" tick={{ fill: "#8A8DA8", fontSize: 10 }} />
                        <PolarRadiusAxis angle={30} domain={[0, 10]} tick={{ fill: "#32354E", fontSize: 8 }} />
                        <Radar
                          name="Candidate"
                          dataKey="value"
                          stroke="#6E63FF"
                          fill="#6E63FF"
                          fillOpacity={0.2}
                        />
                      </RadarChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                {/* Role Fit list */}
                <div className="glass-panel p-6 rounded-2xl border border-border-default flex flex-col space-y-4">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-text-secondary">Job Alignment Index</h3>
                  <div className="space-y-4">
                    {[
                      { name: "ML Engineer", pct: report.role_fit.ml_engineer, color: "from-accent-purple to-accent-purple-light" },
                      { name: "Backend SDE", pct: report.role_fit.backend_sde, color: "from-success to-accent-purple-light" },
                      { name: "Research Scientist", pct: report.role_fit.research, color: "from-accent-purple to-warning" },
                    ].map((role, idx) => (
                      <div key={idx} className="space-y-1">
                        <div className="flex justify-between text-xs font-medium">
                          <span className="text-text-primary">{role.name}</span>
                          <span className="text-text-secondary">{role.pct.toFixed(0)}%</span>
                        </div>
                        <div className="h-1.5 w-full bg-bg-primary rounded-full overflow-hidden border border-border-subtle">
                          <div 
                            className={`h-full bg-gradient-to-r ${role.color} rounded-full`}
                            style={{ width: `${role.pct}%` }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>

              {/* Right Column: Summaries, Signals, Red Flags, Questions */}
              <div className="lg:col-span-2 flex flex-col space-y-8">
                
                {/* Narrative Biography Summary */}
                <div className="glass-panel p-6 rounded-2xl border border-border-default flex flex-col space-y-3">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-text-secondary flex items-center space-x-1.5">
                    <BookOpen className="h-4 w-4 text-accent-purple-light" />
                    <span>Executive Summary</span>
                  </h3>
                  <p className="text-text-secondary text-sm leading-relaxed whitespace-pre-line">
                    {report.summary_recruiter}
                  </p>
                </div>

                {/* Hidden Signals panel */}
                <div className="glass-panel p-6 rounded-2xl border border-border-default flex flex-col space-y-4">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-text-secondary">Verified Signals (What Resume Omits)</h3>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    {report.hidden_signals.map((sig, idx) => (
                      <div 
                        key={idx} 
                        className={`p-4 rounded-xl border flex flex-col space-y-2 ${
                          sig.type === "positive" 
                            ? "border-success/20 bg-success/5" 
                            : "border-error/20 bg-error/5"
                        }`}
                      >
                        <div className="flex items-center space-x-2 text-xs font-semibold">
                          {sig.type === "positive" ? (
                            <CheckCircle className="h-4 w-4 text-success" />
                          ) : (
                            <AlertCircle className="h-4 w-4 text-error" />
                          )}
                          <span className={sig.type === "positive" ? "text-success" : "text-error"}>
                            {sig.type === "positive" ? "Positive Indicator" : "Areas of Concern"}
                          </span>
                        </div>
                        <p className="text-text-primary text-xs leading-snug">{sig.description}</p>
                        <span className="text-[10px] text-text-muted italic">Evidence: {sig.evidence}</span>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Red Flags Panel */}
                {report.red_flags && report.red_flags.length > 0 && (
                  <div className="glass-panel p-6 rounded-2xl border border-error/20 bg-error/5 flex flex-col space-y-4">
                    <h3 className="text-xs font-bold uppercase tracking-wider text-error flex items-center space-x-1.5">
                      <AlertTriangle className="h-4 w-4 text-error" />
                      <span>Auditor Red Flags ({report.red_flags.length})</span>
                    </h3>
                    <div className="space-y-3">
                      {report.red_flags.map((flag, idx) => (
                        <div key={idx} className="p-4 rounded-xl bg-bg-primary/50 border border-error/10 flex flex-col space-y-1">
                          <div className="flex items-center justify-between">
                            <span className="text-xs font-bold text-error uppercase tracking-wider">Severity: {flag.severity}</span>
                            <span className="text-[9px] text-text-muted font-mono">Raised by: {flag.agent_that_found_it}</span>
                          </div>
                          <p className="text-text-primary text-xs leading-snug">{flag.description}</p>
                          <p className="text-[10px] text-text-secondary pl-2 border-l border-border-default mt-1 italic">
                            Discrepancy context: {flag.evidence}
                          </p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Tailored Interview Questions */}
                <div className="glass-panel p-6 rounded-2xl border border-border-default flex flex-col space-y-4">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-text-secondary">Tailored Screening Prompts</h3>
                  <div className="space-y-3">
                    {report.interview_questions.map((q, idx) => (
                      <div key={idx} className="border border-border-default rounded-xl overflow-hidden bg-bg-primary/30">
                        <button
                          onClick={() => toggleQuestion(idx)}
                          className="w-full p-4 flex items-center justify-between gap-4 text-left transition-colors hover:bg-bg-primary/50"
                        >
                          <div className="space-y-1">
                            <span className="text-[9px] font-bold text-accent-purple-light uppercase tracking-widest px-2 py-0.5 bg-accent-purple/10 rounded">
                              {q.target_area} ({q.difficulty})
                            </span>
                            <h4 className="text-xs font-semibold text-text-primary mt-1">{q.question}</h4>
                          </div>
                          {expandedQuestions[idx] ? <ChevronUp className="h-4 w-4 text-text-muted" /> : <ChevronDown className="h-4 w-4 text-text-muted" />}
                        </button>
                        
                        {expandedQuestions[idx] && (
                          <div className="p-4 bg-bg-primary/70 border-t border-border-subtle text-xs text-text-secondary">
                            <span className="font-bold text-text-primary block mb-1">Why prompt this?</span>
                            <p className="leading-relaxed">{q.reasoning}</p>
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </motion.div>
          ) : (
            <motion.div
              key="technical"
              initial={{ opacity: 0, y: 15 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -15 }}
              transition={{ duration: 0.3 }}
              className="flex flex-col space-y-8 text-left"
            >
              {/* Technical Bio Summary */}
              <div className="glass-panel p-6 rounded-2xl border border-border-default flex flex-col space-y-3">
                <h3 className="text-xs font-bold uppercase tracking-wider text-text-secondary flex items-center space-x-1.5">
                  <Code2 className="h-4 w-4 text-accent-purple-light" />
                  <span>Technical Assessment Synopsis</span>
                </h3>
                <p className="text-text-secondary text-sm leading-relaxed whitespace-pre-line">
                  {report.summary_technical}
                </p>
              </div>

              {/* Skill Matrix Table */}
              <div className="glass-panel p-6 rounded-2xl border border-border-default overflow-hidden flex flex-col space-y-4">
                <h3 className="text-xs font-bold uppercase tracking-wider text-text-secondary">Claims Fact-Check Matrix</h3>
                <div className="overflow-x-auto">
                  <table className="w-full text-xs text-left border-collapse">
                    <thead>
                      <tr className="border-b border-border-default text-text-muted uppercase text-[9px] tracking-wider">
                        <th className="py-3 px-4 font-bold">Skill</th>
                        <th className="py-3 px-4 font-bold">Claimed Level</th>
                        <th className="py-3 px-4 font-bold">Audited Level</th>
                        <th className="py-3 px-4 font-bold">Supporting Evidence</th>
                        <th className="py-3 px-4 font-bold">Limiting Factor</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border-subtle">
                      {report.skill_assessments.map((skill, idx) => (
                        <tr key={idx} className="hover:bg-bg-primary/20">
                          <td className="py-3.5 px-4 font-semibold text-text-primary">{skill.skill_name}</td>
                          <td className="py-3.5 px-4">
                            <span className="px-2 py-0.5 rounded border border-border-default bg-bg-primary text-[10px]">
                              {skill.claimed_level}
                            </span>
                          </td>
                          <td className="py-3.5 px-4">
                            <span className={`px-2 py-0.5 rounded border text-[10px] font-bold ${getLevelColor(skill.actual_level)}`}>
                              {skill.actual_level}
                            </span>
                          </td>
                          <td className="py-3.5 px-4 text-text-secondary max-w-[200px] truncate" title={skill.evidence_for}>
                            {skill.evidence_for}
                          </td>
                          <td className="py-3.5 px-4 text-text-secondary max-w-[200px] truncate" title={skill.limiting_factor}>
                            {skill.limiting_factor || "N/A"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Claims Breakdown expandables */}
              <div className="glass-panel p-6 rounded-2xl border border-border-default flex flex-col space-y-4">
                <h3 className="text-xs font-bold uppercase tracking-wider text-text-secondary">Detailed Claim Audits</h3>
                <div className="space-y-3">
                  {report.claims.map((claim) => (
                    <div key={claim.id} className="border border-border-default rounded-xl overflow-hidden bg-bg-primary/20">
                      <button
                        onClick={() => toggleClaim(claim.id)}
                        className="w-full p-4 flex items-center justify-between gap-4 text-left transition-colors hover:bg-bg-primary/45"
                      >
                        <div className="flex-1 space-y-1">
                          <div className="flex items-center space-x-2">
                            <span className={`px-2 py-0.5 rounded border text-[9px] font-bold ${getVerdictColor(claim.verdict)}`}>
                              {claim.verdict}
                            </span>
                            <span className="text-[10px] text-text-muted font-mono">{claim.category}</span>
                          </div>
                          <h4 className="text-xs font-semibold text-text-primary mt-1">{claim.text}</h4>
                        </div>

                        <div className="flex items-center space-x-4">
                          <div className="hidden sm:flex flex-col items-end space-y-1">
                            <span className="text-[9px] text-text-secondary uppercase">Confidence</span>
                            <div className="h-1 w-16 bg-bg-primary rounded-full overflow-hidden border border-border-subtle">
                              <div className="h-full bg-accent-purple" style={{ width: `${claim.confidence}%` }} />
                            </div>
                          </div>
                          {expandedClaims[claim.id] ? <ChevronUp className="h-4 w-4 text-text-muted" /> : <ChevronDown className="h-4 w-4 text-text-muted" />}
                        </div>
                      </button>

                      {expandedClaims[claim.id] && (
                        <div className="p-5 bg-bg-primary/60 border-t border-border-subtle text-xs space-y-4">
                          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                            <div>
                              <span className="font-bold text-text-secondary block mb-1">Verifiability & Specificity</span>
                              <p className="text-text-primary">Verifiability: {claim.verifiability} | Specificity: {claim.specificity}</p>
                            </div>
                            {claim.adversarial_challenge && (
                              <div className="md:col-span-2">
                                <span className="font-bold text-error block mb-1">Adversarial Challenge Findings</span>
                                <p className="text-text-primary bg-error/5 p-3 rounded-lg border border-error/15 text-[11px] leading-relaxed">
                                  {claim.adversarial_challenge}
                                </p>
                              </div>
                            )}
                          </div>
                          {claim.evidence_chunk_ids && claim.evidence_chunk_ids.length > 0 && (
                            <div>
                              <span className="font-bold text-text-secondary block mb-1">Indexed Claims Evidence Reference ID</span>
                              <div className="flex flex-wrap gap-1.5">
                                {claim.evidence_chunk_ids.map((cid, i) => (
                                  <span key={i} className="px-2 py-0.5 bg-bg-primary border border-border-default rounded font-mono text-[9px] text-text-secondary">
                                    {cid}
                                  </span>
                                ))}
                              </div>
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>

              {/* Repos analyses grids */}
              {report.repo_analyses && report.repo_analyses.length > 0 && (
                <div className="glass-panel p-6 rounded-2xl border border-border-default flex flex-col space-y-4">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-text-secondary">Repository Code Quality Review</h3>
                  <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                    {report.repo_analyses.map((repo, idx) => (
                      <div key={idx} className="p-5 rounded-xl border border-border-default bg-bg-primary/30 flex flex-col justify-between space-y-4">
                        <div className="space-y-2">
                          <div className="flex items-center justify-between">
                            <h4 className="text-xs font-bold text-text-primary flex items-center space-x-1.5">
                              <svg className="h-3.5 w-3.5 text-text-muted" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M15 22v-4a4.8 4.8 0 0 0-1-3.5c3 0 6-2 6-5.5.08-1.25-.27-2.48-1-3.5.28-1.15.28-2.35 0-3.5 0 0-1 0-3 1.5-2.64-.5-5.36-.5-8 0C6 2 5 2 5 2c-.3 1.15-.3 2.35 0 3.5A5.403 5.403 0 0 0 4 9c0 3.5 3 5.5 6 5.5-.39.49-.68 1.05-.85 1.65-.17.6-.22 1.23-.15 1.85v4"></path><path d="M9 18c-4.51 2-5-2-7-2"></path></svg>
                              <span className="truncate max-w-[120px]">{repo.repo_name}</span>
                            </h4>
                            <span className={`px-2 py-0.5 rounded border text-[9px] font-bold ${
                              repo.originality_signal === "HIGH" 
                                ? "bg-success/15 border-success/30 text-success" 
                                : "bg-warning/15 border-warning/30 text-warning"
                            }`}>
                              {repo.originality_signal} ORIGIN
                            </span>
                          </div>

                          {/* Depth Ring Score */}
                          <div className="flex items-center justify-between text-xs pt-2">
                            <span className="text-text-secondary">Depth Score:</span>
                            <span className="font-bold text-accent-purple-light">{repo.depth_score.toFixed(1)}/10</span>
                          </div>
                        </div>

                        {/* Checklist of parameters */}
                        <div className="space-y-1.5 border-t border-b border-border-subtle py-3 text-[10px]">
                          <div className="flex items-center justify-between">
                            <span className="text-text-secondary">Quality Directory:</span>
                            <span className={repo.folder_structure_score >= 6.5 ? "text-success font-semibold" : "text-warning"}>
                              {repo.folder_structure_score.toFixed(1)}/10
                            </span>
                          </div>
                          <div className="flex items-center justify-between">
                            <span className="text-text-secondary">Error Safety:</span>
                            <span className={repo.has_proper_error_handling ? "text-success font-semibold" : "text-text-muted"}>
                              {repo.has_proper_error_handling ? "Present" : "Missing"}
                            </span>
                          </div>
                          <div className="flex items-center justify-between">
                            <span className="text-text-secondary">Test Files:</span>
                            <span className={repo.has_tests ? "text-success font-semibold" : "text-text-muted"}>
                              {repo.has_tests ? "Present" : "Missing"}
                            </span>
                          </div>
                          <div className="flex items-center justify-between">
                            <span className="text-text-secondary">README Documentation:</span>
                            <span className={repo.readme_quality_score >= 6.5 ? "text-success font-semibold" : "text-warning"}>
                              {repo.readme_quality_score.toFixed(1)}/10
                            </span>
                          </div>
                        </div>

                        <div className="text-[10px] space-y-1 leading-normal">
                          <p className="text-text-primary">
                            <strong className="text-[9px] uppercase tracking-wider text-text-secondary block">Strongest Evidence</strong>
                            {repo.strongest_evidence}
                          </p>
                          <p className="text-text-primary pt-2">
                            <strong className="text-[9px] uppercase tracking-wider text-text-secondary block">Weakest Area</strong>
                            {repo.weakest_area}
                          </p>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Behavior analytics */}
              {report.behavior_analysis && (
                <div className="glass-panel p-6 rounded-2xl border border-border-default flex flex-col space-y-4">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-text-secondary">Git Behavior Metrics</h3>
                  <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                    <div className="p-4 rounded-xl bg-bg-primary/30 border border-border-default flex flex-col justify-between">
                      <span className="text-[10px] uppercase font-bold text-text-muted tracking-wider">Consistency Index</span>
                      <span className="text-2xl font-bold text-accent-purple-light my-2">
                        {(report.behavior_analysis.consistency_index * 100).toFixed(0)}%
                      </span>
                      <p className="text-[10px] text-text-secondary">
                        Active weeks: {report.behavior_analysis.active_weeks} of {report.behavior_analysis.total_weeks} (52-week calendar tracking)
                      </p>
                    </div>

                    <div className="p-4 rounded-xl bg-bg-primary/30 border border-border-default flex flex-col justify-between">
                      <span className="text-[10px] uppercase font-bold text-text-muted tracking-wider">Burst Activity Pattern</span>
                      <span className={`text-2xl font-bold my-2 ${report.behavior_analysis.burst_detected ? "text-warning" : "text-success"}`}>
                        {report.behavior_analysis.burst_detected ? "BURST DETECTED" : "UNIFORM"}
                      </span>
                      <p className="text-[10px] text-text-secondary">
                        {report.behavior_analysis.burst_detected 
                          ? `High concentration spikes clustered during: ${report.behavior_analysis.burst_period || "unknown dates"}` 
                          : "Commits are distributed evenly across months without high spike clusters."}
                      </p>
                    </div>

                    <div className="p-4 rounded-xl bg-bg-primary/30 border border-border-default flex flex-col justify-between">
                      <span className="text-[10px] uppercase font-bold text-text-muted tracking-wider">Contribution Slope</span>
                      <span className="text-2xl font-bold text-success my-2">
                        {report.behavior_analysis.growth_curve_direction}
                      </span>
                      <p className="text-[10px] text-text-secondary">
                        Slope calculates whether the complexity of code and repositories is growing over time.
                      </p>
                    </div>
                  </div>
                </div>
              )}

              {/* LeetCode progression chart */}
              {report.problem_solving_analysis && (
                <div className="glass-panel p-6 rounded-2xl border border-border-default flex flex-col space-y-4">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-text-secondary">LeetCode DSA Breakdown</h3>
                  <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 items-center">
                    
                    <div className="lg:col-span-1 space-y-4">
                      <div className="p-5 rounded-xl bg-bg-primary/30 border border-border-default text-left">
                        <span className="text-[10px] uppercase text-text-muted font-bold block mb-1">Total Solved Problems</span>
                        <span className="text-3xl font-extrabold text-text-primary block">
                          {report.problem_solving_analysis.total_solved}
                        </span>
                        <p className="text-[10px] text-text-secondary mt-1">
                          Algorithm Focus: <span className="text-success font-semibold">{report.problem_solving_analysis.growth_signal} GROWTH</span>
                        </p>
                      </div>

                      {/* Difficulty values */}
                      <div className="grid grid-cols-3 gap-2">
                        <div className="p-2.5 rounded bg-success/5 border border-success/15 text-center">
                          <span className="text-[9px] text-success font-semibold block uppercase">Easy</span>
                          <span className="text-sm font-bold text-text-primary">{report.problem_solving_analysis.easy_count}</span>
                        </div>
                        <div className="p-2.5 rounded bg-warning/5 border border-warning/15 text-center">
                          <span className="text-[9px] text-warning font-semibold block uppercase">Medium</span>
                          <span className="text-sm font-bold text-text-primary">{report.problem_solving_analysis.medium_count}</span>
                        </div>
                        <div className="p-2.5 rounded bg-error/5 border border-error/15 text-center">
                          <span className="text-[9px] text-error font-semibold block uppercase">Hard</span>
                          <span className="text-sm font-bold text-text-primary">{report.problem_solving_analysis.hard_count}</span>
                        </div>
                      </div>
                    </div>

                    <div className="lg:col-span-2 p-4 bg-bg-primary/35 rounded-xl border border-border-default">
                      <span className="text-[10px] uppercase text-text-secondary font-bold block mb-4 text-left">Category Skill Focus</span>
                      <div className="flex flex-wrap gap-2">
                        {report.problem_solving_analysis.strongest_categories?.map((cat, idx) => (
                          <span key={idx} className="px-3 py-1 bg-accent-purple/10 border border-accent-purple/20 text-accent-purple-light rounded-lg text-xs font-medium">
                            {cat}
                          </span>
                        ))}
                      </div>
                    </div>
                  </div>
                </div>
              )}
            </motion.div>
          )}
        </AnimatePresence>

        {/* STUDENT MODE SUGGESTIONS SECTION */}
        {report.mode === "student" && report.student_suggestions && report.student_suggestions.length > 0 && (
          <div className="glass-panel p-6 rounded-2xl border border-accent-purple/25 bg-accent-purple/5 flex flex-col space-y-4">
            <h3 className="text-xs font-bold uppercase tracking-wider text-accent-purple-light flex items-center space-x-1.5">
              <Award className="h-4 w-4 text-accent-purple-light" />
              <span>Recommended Profile Upgrades ({report.student_suggestions.length})</span>
            </h3>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {report.student_suggestions.map((sug, idx) => (
                <div key={idx} className="p-5 rounded-xl bg-bg-primary/60 border border-border-default flex flex-col justify-between space-y-4">
                  <div className="space-y-2">
                    <span className="text-[9px] font-bold text-accent-purple-light uppercase tracking-widest bg-accent-purple/10 px-2 py-0.5 rounded">
                      Area: {sug.area}
                    </span>
                    <p className="text-xs text-text-secondary">
                      <strong className="text-[10px] text-text-primary block mb-0.5">Current State</strong>
                      {sug.current_state}
                    </p>
                    <p className="text-xs text-text-primary">
                      <strong className="text-[10px] text-accent-purple-light block mb-0.5">Recommended Actions</strong>
                      {sug.specific_action}
                    </p>
                  </div>

                  <div className="border-t border-border-subtle pt-3 flex items-center justify-between text-[10px] font-semibold">
                    <span className="text-text-muted">EXPECTED IMPACT</span>
                    <span className="text-success font-bold">{sug.expected_impact}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
