import React, { useState, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import { useDropzone } from "react-dropzone";
import { useStore } from "../store/useStore";
import api from "../utils/api";
import { 
  UploadCloud, CheckCircle, AlertCircle, HelpCircle, 
  ChevronDown, ChevronUp, ShieldAlert, Cpu, Sparkles, Database 
} from "lucide-react";

export default function UploadPage() {
  const navigate = useNavigate();
  const resetPipeline = useStore((state) => state.resetPipeline);
  const setSessionId = useStore((state) => state.setSessionId);
  const token = useStore((state) => state.token);
  const setSession = useStore((state) => state.setSession);

  // Form states
  const [mode, setMode] = useState("recruiter"); // recruiter vs student
  const [file, setFile] = useState(null);
  const [github, setGithub] = useState("");
  const [leetcode, setLeetcode] = useState("");
  
  // Validation / Loader states
  const [isValidatingGh, setIsValidatingGh] = useState(false);
  const [ghError, setGhError] = useState("");
  const [ghValid, setGhValid] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorText, setErrorText] = useState("");

  // Expandable states
  const [showHowItWorks, setShowHowItWorks] = useState(false);

  // Setup mock session if none exists in dev
  React.useEffect(() => {
    if (!token) {
      // In dev mode, set a dummy Supabase JWT token to allow requests if MOCK_AUTH=true is active
      setSession({ email: "developer@resumeverify.ai" }, "mock-session-jwt-token");
    }
  }, [token, setSession]);

  // Dropzone setup
  const onDrop = useCallback((acceptedFiles, rejectedFiles) => {
    setErrorText("");
    if (rejectedFiles && rejectedFiles.length > 0) {
      const rej = rejectedFiles[0];
      if (rej.errors[0]?.code === "file-invalid-type") {
        setErrorText("Only PDF files are supported.");
      } else if (rej.errors[0]?.code === "file-too-large") {
        setErrorText("File size must be under 10MB.");
      } else {
        setErrorText(rej.errors[0]?.message);
      }
      return;
    }
    if (acceptedFiles && acceptedFiles.length > 0) {
      setFile(acceptedFiles[0]);
    }
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { "application/pdf": [".pdf"] },
    maxSize: 10 * 1024 * 1024,
    multiple: false
  });

  // Debounced/blur GitHub verification
  const handleGithubBlur = async () => {
    const username = github.trim();
    if (!username) {
      setGhError("");
      setGhValid(false);
      return;
    }

    setIsValidatingGh(true);
    setGhError("");
    setGhValid(false);

    try {
      const resp = await api.get(`/api/validate/github/${username}`);
      if (resp.data.exists) {
        setGhValid(true);
      } else {
        setGhError("GitHub username does not exist.");
      }
    } catch (err) {
      setGhError(err.message || "Failed to validate GitHub handle.");
    } finally {
      setIsValidatingGh(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!file) {
      setErrorText("Please upload a PDF resume.");
      return;
    }
    if (github.trim() && !ghValid && !ghError) {
      setErrorText("Please wait until GitHub validation completes.");
      return;
    }

    setIsSubmitting(true);
    setErrorText("");
    resetPipeline();

    try {
      // 1. Upload PDF resume first
      const uploadFormData = new FormData();
      uploadFormData.append("file", file);
      
      const uploadResp = await api.post("/api/upload/resume", uploadFormData);
      
      const resumeId = uploadResp.data.resume_id;

      // 2. Start dynamic agent pipeline verification
      const startFormData = new FormData();
      startFormData.append("resume_id", resumeId);
      if (github.trim()) startFormData.append("github_handle", github.trim());
      if (leetcode.trim()) startFormData.append("leetcode_handle", leetcode.trim());
      startFormData.append("mode", mode);

      const verifyResp = await api.post("/api/verify/start", startFormData);
      
      const sessionId = verifyResp.data.session_id;
      setSessionId(sessionId);
      
      // Navigate to live page
      navigate(`/analyze/${sessionId}`);
    } catch (err) {
      setErrorText(err.message || "Failed to initialize candidate analysis.");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="relative min-h-screen w-full flex items-center justify-center p-4 md:p-8 overflow-hidden tech-grid">
      {/* Drifting aurora meshes */}
      <div className="aurora-mesh" />

      {/* Main Container */}
      <div className="relative z-10 max-w-6xl w-full grid grid-cols-1 lg:grid-cols-2 gap-12 items-center">
        
        {/* Left Column: Hero & Product Info */}
        <div className="flex flex-col justify-center space-y-8 text-left">
          <div className="inline-flex items-center space-x-2 px-3 py-1 rounded-full border border-accent-purple/20 bg-accent-purple/5 text-xs text-accent-purple-light w-fit">
            <Sparkles className="h-3 w-3" />
            <span>Multi-Agent Candidate Intelligence Platform</span>
          </div>

          <h1 className="text-4xl md:text-5xl lg:text-6xl font-bold tracking-tight text-text-primary leading-tight">
            Turn technical claims into an <span className="bg-gradient-to-r from-accent-purple via-accent-purple-light to-success bg-clip-text text-transparent">evidence trail</span>.
          </h1>

          <p className="text-text-secondary text-base md:text-lg leading-relaxed max-w-lg">
            Combine resume claims with public code and optional coding profiles to produce an evidence-aware technical brief.
          </p>

          {/* Features bullet list */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6 pt-4">
            <div className="flex flex-col space-y-2 p-4 rounded-xl border border-border-default bg-bg-card/50">
              <Cpu className="h-5 w-5 text-accent-purple-light" />
              <h3 className="font-semibold text-text-primary text-sm">Orchestrated ReAct</h3>
              <p className="text-text-secondary text-xs">Self-correcting agents run tools to dissect raw code structures.</p>
            </div>
            <div className="flex flex-col space-y-2 p-4 rounded-xl border border-border-default bg-bg-card/50">
              <Database className="h-5 w-5 text-success" />
              <h3 className="font-semibold text-text-primary text-sm">Indexed RAG Audit</h3>
              <p className="text-text-secondary text-xs">FAISS indexes extracted resume text for traceable evidence lookup.</p>
            </div>
            <div className="flex flex-col space-y-2 p-4 rounded-xl border border-border-default bg-bg-card/50">
              <ShieldAlert className="h-5 w-5 text-warning" />
              <h3 className="font-semibold text-text-primary text-sm">Anti-Fraud Screen</h3>
              <p className="text-text-secondary text-xs">Heuristics surface copied-code signals and evidence gaps for review.</p>
            </div>
          </div>

          {/* Expandable How it Works */}
          <div className="border-t border-border-default pt-6">
            <button
              onClick={() => setShowHowItWorks(!showHowItWorks)}
              className="inline-flex items-center space-x-2 text-text-primary hover:text-accent-purple-light transition-colors text-sm font-medium"
            >
              <span>How it works</span>
              {showHowItWorks ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
            </button>
            
            {showHowItWorks && (
              <div className="mt-4 pl-4 border-l border-accent-purple/20 space-y-4 text-xs text-text-secondary transition-all">
                <p>
                  <strong className="text-text-primary block mb-1">1. Parse & Index</strong>
                  PyMuPDF extracts the resume, then the pipeline indexes the text for evidence retrieval.
                </p>
                <p>
                  <strong className="text-text-primary block mb-1">2. Run ReAct Agents</strong>
                  Optional GitHub and LeetCode inputs activate the relevant evidence collectors.
                </p>
                <p>
                  <strong className="text-text-primary block mb-1">3. Adversarial Check & Resolve</strong>
                  The adversarial and critic stages flag conflicts and uncertainty before the report agent writes the dossier.
                </p>
              </div>
            )}
          </div>
        </div>

        {/* Right Column: Upload Card */}
        <div className="glass-panel p-8 rounded-2xl flex flex-col space-y-6 max-w-md w-full mx-auto shadow-2xl relative">
          <div className="flex flex-col space-y-2">
            <h2 className="text-xl font-bold text-text-primary">Auditor Panel</h2>
            <p className="text-text-secondary text-xs">Create a review session from a resume and optional public profiles.</p>
          </div>

          {/* Mode Selector */}
          <div className="flex p-1 bg-bg-primary border border-border-default rounded-lg">
            <button
              type="button"
              onClick={() => setMode("recruiter")}
              className={`flex-1 py-2 text-center text-xs font-semibold rounded-md transition-all ${
                mode === "recruiter"
                  ? "bg-accent-purple text-text-primary shadow-lg"
                  : "text-text-secondary hover:text-text-primary"
              }`}
            >
              Analyze a candidate
            </button>
            <button
              type="button"
              onClick={() => setMode("student")}
              className={`flex-1 py-2 text-center text-xs font-semibold rounded-md transition-all ${
                mode === "student"
                  ? "bg-accent-purple text-text-primary shadow-lg"
                  : "text-text-secondary hover:text-text-primary"
              }`}
            >
              Analyze my own profile
            </button>
          </div>

          {/* Submission Form */}
          <form onSubmit={handleSubmit} className="flex flex-col space-y-5">
            {/* Resume Dropzone */}
            <div className="flex flex-col space-y-2">
              <label className="text-[10px] font-bold text-text-secondary uppercase tracking-widest">
                {mode === "recruiter" ? "Resume PDF" : "Your Resume PDF"}
              </label>
              
              <div 
                {...getRootProps()} 
                className={`border-2 border-dashed rounded-xl p-6 text-center cursor-pointer transition-all ${
                  isDragActive 
                    ? "border-accent-purple bg-accent-purple/5" 
                    : file 
                      ? "border-success bg-success/5" 
                      : "border-border-default bg-bg-primary/50 hover:border-accent-purple/50"
                }`}
              >
                <input {...getInputProps()} />
                <div className="flex flex-col items-center space-y-2">
                  <UploadCloud className={`h-8 w-8 ${file ? "text-success" : "text-text-secondary"}`} />
                  {file ? (
                    <div className="text-xs">
                      <span className="font-semibold text-text-primary block truncate max-w-[200px]">{file.name}</span>
                      <span className="text-text-secondary">{(file.size / (1024 * 1024)).toFixed(2)} MB</span>
                    </div>
                  ) : (
                    <div className="text-xs text-text-secondary">
                      <span className="text-text-primary font-semibold block">Drop PDF here</span>
                      or click to browse
                    </div>
                  )}
                </div>
              </div>
            </div>

            {/* GitHub Username Input */}
            <div className="flex flex-col space-y-2">
              <label className="text-[10px] font-bold text-text-secondary uppercase tracking-widest">
                 GitHub Handle <span className="text-text-muted normal-case tracking-normal">(optional)</span>
              </label>
              <div className="relative flex items-center bg-bg-primary border border-border-default rounded-lg focus-within:border-accent-purple transition-all">
                <span className="pl-3 text-xs text-text-muted select-none">github.com/</span>
                <input
                  type="text"
                  value={github}
                  onChange={(e) => {
                    setGithub(e.target.value);
                    setGhValid(false);
                    setGhError("");
                  }}
                  onBlur={handleGithubBlur}
                  placeholder="username"
                  className="w-full bg-transparent p-2.5 text-xs text-text-primary outline-none"
                />
                
                <div className="absolute right-3 flex items-center">
                  {isValidatingGh && (
                    <div className="animate-spin rounded-full h-4 w-4 border-2 border-accent-purple border-t-transparent" />
                  )}
                  {ghValid && <CheckCircle className="h-4 w-4 text-success" />}
                  {ghError && <AlertCircle className="h-4 w-4 text-error" />}
                </div>
              </div>
              {ghError && <span className="text-[10px] text-error pl-1">{ghError}</span>}
            </div>

            {/* LeetCode Handle Input */}
            <div className="flex flex-col space-y-2">
              <label className="text-[10px] font-bold text-text-secondary uppercase tracking-widest">
                 LeetCode Username <span className="text-text-muted normal-case tracking-normal">(optional)</span>
              </label>
              <input
                type="text"
                value={leetcode}
                onChange={(e) => setLeetcode(e.target.value)}
                placeholder={mode === "recruiter" ? "e.g., torvalds" : "your leetcode profile name"}
                className="bg-bg-primary border border-border-default rounded-lg p-2.5 text-xs text-text-primary focus:border-accent-purple outline-none"
              />
            </div>

            {/* Error notifications */}
            {errorText && (
              <div className="flex items-center space-x-2 text-xs text-error bg-error/5 p-3 rounded-lg border border-error/20">
                <AlertCircle className="h-4 w-4 flex-shrink-0" />
                <span>{errorText}</span>
              </div>
            )}

            {/* Submit Button */}
            <button
              type="submit"
              disabled={isSubmitting || !file || (github && !ghValid)}
              className={`w-full py-3 rounded-lg text-xs font-semibold text-text-primary flex items-center justify-center space-x-2 transition-all ${
                isSubmitting || !file || (github && !ghValid)
                  ? "bg-bg-primary border border-border-default text-text-muted cursor-not-allowed"
                  : "bg-accent-purple hover:bg-accent-purple/90 glow-accent shadow-lg"
              }`}
            >
              {isSubmitting ? (
                <>
                  <div className="animate-spin rounded-full h-4 w-4 border-2 border-text-primary border-t-transparent" />
                  <span>Compiling session...</span>
                </>
              ) : (
                <span>
                  {mode === "recruiter" ? "Start evidence review" : "Review my profile"}
                </span>
              )}
            </button>
          </form>

          {/* Privacy Note */}
          <div className="text-center pt-2">
            <span className="text-[10px] text-text-muted inline-flex items-center justify-center space-x-1">
              <HelpCircle className="h-3 w-3" />
              <span>We store indexes temporarily. Cleared after 24 hrs.</span>
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
