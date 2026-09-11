import React, { useEffect, useRef, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { useStore } from "../store/useStore";
import { 
  Terminal, ShieldAlert, Cpu, CheckCircle2, AlertCircle,
  MessageSquare, ArrowRight
} from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";

export default function LiveAnalysisPage() {
  const { sessionId } = useParams();
  const navigate = useNavigate();
  
  // Zustand store mappings
  const sessionStatus = useStore((state) => state.sessionStatus);
  const progress = useStore((state) => state.progress);
  const estimatedTime = useStore((state) => state.estimatedTime);
  const setEstimatedTime = useStore((state) => state.setEstimatedTime);
  const agents = useStore((state) => state.agents);
  const thoughts = useStore((state) => state.thoughts);
  const addThought = useStore((state) => state.addThought);
  const updateAgent = useStore((state) => state.updateAgent);

  const [activeAgentId, setActiveAgentId] = useState("resume_agent");
  const [connectionError, setConnectionError] = useState(false);
  const feedEndRef = useRef(null);

  // Auto-scroll feed on new thoughts
  useEffect(() => {
    feedEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [thoughts]);

  // Countdown timer for estimated duration
  useEffect(() => {
    if (sessionStatus !== "running" || estimatedTime <= 0) return;
    const timer = setInterval(() => {
      setEstimatedTime(Math.max(0, estimatedTime - 1));
    }, 1000);
    return () => clearInterval(timer);
  }, [sessionStatus, estimatedTime, setEstimatedTime]);

  // Establish SSE Connection
  useEffect(() => {
    if (!sessionId) return;

    setConnectionError(false);
    const apiUrl = import.meta.env.VITE_API_URL || "http://localhost:8000";
    const eventSource = new EventSource(`${apiUrl}/api/verify/stream/${sessionId}`);

    eventSource.addEventListener("agent_started", (e) => {
      const data = JSON.parse(e.data);
      updateAgent(data.agent_id, { status: "RUNNING" });
      setActiveAgentId(data.agent_id);
    });

    eventSource.addEventListener("agent_thought", (e) => {
      const data = JSON.parse(e.data);
      addThought(data.agent_id, data.text, "thought");
    });

    eventSource.addEventListener("agent_tool_call", (e) => {
      const data = JSON.parse(e.data);
      // Format tools call as thought lines
      addThought(data.agent_id, `\n\nCall: ${data.tool_name}(${data.input_summary})\n`, "tool");
    });

    eventSource.addEventListener("agent_done", (e) => {
      const data = JSON.parse(e.data);
      updateAgent(data.agent_id, { 
        status: "DONE", 
        confidence: data.confidence, 
        duration: data.duration_ms 
      });
    });

    eventSource.addEventListener("agent_failed", (e) => {
      const data = JSON.parse(e.data);
      updateAgent(data.agent_id, { status: "FAILED" });
      addThought(data.agent_id, `\n\nError: Agent execution failed. Reason: ${data.reason}\n`, "error");
    });

    eventSource.addEventListener("inter_agent_msg", (e) => {
      const data = JSON.parse(e.data);
      addThought(
        data.from_agent, 
        `Inter-Agent Communication: ${data.from_agent} ➔ ${data.to_agent}: "${data.message_summary}"`, 
        "message"
      );
    });

    eventSource.addEventListener("pipeline_done", () => {
      // Wait 1.5 seconds before routing to the report page
      setTimeout(() => {
        eventSource.close();
        navigate(`/report/${sessionId}`);
      }, 1500);
    });

    eventSource.onerror = (err) => {
      console.error("SSE connection failed", err);
      setConnectionError(true);
      eventSource.close();
    };

    return () => {
      eventSource.close();
    };
  }, [sessionId, addThought, updateAgent, navigate]);

  // Helper to color-code statuses
  const getStatusBadge = (status, conf) => {
    switch (status) {
      case "WAITING":
        return <span className="text-[10px] font-bold text-text-muted">WAITING</span>;
      case "RUNNING":
        return (
          <span className="flex items-center space-x-1.5 text-[10px] font-bold text-accent-purple-light">
            <span className="h-1.5 w-1.5 rounded-full bg-accent-purple animate-ping" />
            <span>RUNNING</span>
          </span>
        );
      case "DONE":
        return (
          <span className="text-[10px] font-bold text-success flex items-center space-x-1">
            <CheckCircle2 className="h-3 w-3" />
            <span>{(conf ? conf * 100 : 80).toFixed(0)}% CONF</span>
          </span>
        );
      case "FAILED":
        return (
          <span className="text-[10px] font-bold text-error flex items-center space-x-1">
            <AlertCircle className="h-3 w-3" />
            <span>FAILED</span>
          </span>
        );
      default:
        return null;
    }
  };

  const getAgentIcon = (id) => {
    if (id === "adversarial") return <ShieldAlert className="h-4 w-4" />;
    return <Cpu className="h-4 w-4" />;
  };

  return (
    <div className="relative min-h-screen w-full flex flex-col p-4 md:p-8 overflow-hidden tech-grid">
      {/* Background aurora mesh */}
      <div className="aurora-mesh" />

      {/* Top Banner Notifications */}
      {connectionError && (
        <div className="relative z-20 max-w-lg mx-auto w-full mb-4 flex items-center justify-between p-3 rounded-lg border border-error/20 bg-error/10 text-xs text-text-primary">
          <span className="flex items-center space-x-2">
            <AlertCircle className="h-4 w-4 text-error" />
            <span>Real-time thought stream disconnected. Attempting to reload...</span>
          </span>
          <button 
            onClick={() => window.location.reload()} 
            className="px-2 py-1 bg-error/20 border border-error/30 rounded hover:bg-error/30 transition-all font-semibold"
          >
            Retry
          </button>
        </div>
      )}

      {/* Layout Content */}
      <div className="relative z-10 flex-1 max-w-6xl w-full mx-auto grid grid-cols-1 lg:grid-cols-3 gap-8">
        
        {/* Left Side: Agent Pipeline Status Stack */}
        <div className="flex flex-col space-y-6">
          <div className="flex flex-col space-y-1">
            <h2 className="text-xl font-bold text-text-primary">Orchestration Graph</h2>
            <p className="text-text-secondary text-xs">Tracking active agents compiling candidates details.</p>
          </div>

          <div className="flex flex-col space-y-3">
            {Object.entries(agents).map(([id, val]) => (
              <div 
                key={id}
                className={`glass-panel p-4 rounded-xl flex items-center justify-between border transition-all ${
                  activeAgentId === id 
                    ? "border-accent-purple/40 bg-accent-purple/5 glow-accent" 
                    : val.status === "DONE" 
                      ? "border-success/20 bg-success/5" 
                      : "border-border-default"
                }`}
              >
                <div className="flex items-center space-x-3">
                  <div className={`p-2 rounded-lg ${
                    activeAgentId === id 
                      ? "bg-accent-purple/20 text-accent-purple-light" 
                      : val.status === "DONE"
                        ? "bg-success/20 text-success"
                        : "bg-bg-primary text-text-muted"
                  }`}>
                    {getAgentIcon(id)}
                  </div>
                  <div className="text-left">
                    <h4 className="text-xs font-semibold text-text-primary">{val.name}</h4>
                    <span className="text-[10px] text-text-secondary">
                      {val.duration ? `Completed in ${(val.duration/1000).toFixed(1)}s` : "Awaiting activation"}
                    </span>
                  </div>
                </div>

                <div>
                  {getStatusBadge(val.status, val.confidence)}
                </div>
              </div>
            ))}
          </div>

          {/* Progress Section */}
          <div className="glass-panel p-5 rounded-xl border border-border-default flex flex-col space-y-4">
            <div className="flex items-center justify-between text-xs font-semibold">
              <span className="text-text-secondary">Compilation Progress</span>
              <span className="text-accent-purple-light">{progress}%</span>
            </div>
            
            {/* Progress Bar Container */}
            <div className="h-2 w-full bg-bg-primary rounded-full overflow-hidden border border-border-default">
              <motion.div 
                className="h-full bg-gradient-to-r from-accent-purple to-accent-purple-light rounded-full"
                animate={{ width: `${progress}%` }}
                transition={{ duration: 0.8, ease: "easeOut" }}
              />
            </div>

            <div className="flex items-center justify-between text-[10px] text-text-muted uppercase tracking-widest font-semibold">
              <span>Status: {progress === 100 ? "Finalizing report" : "Running agents"}</span>
              <span>Est. {estimatedTime}s left</span>
            </div>
          </div>
        </div>

        {/* Right Side: Streaming Thoughts Panel */}
        <div className="lg:col-span-2 flex flex-col h-[75vh] md:h-[80vh] glass-panel rounded-2xl border border-border-default overflow-hidden relative shadow-2xl">
          
          {/* Terminal Header */}
          <div className="flex items-center justify-between px-6 py-4 border-b border-border-default bg-bg-primary/80 backdrop-blur">
            <div className="flex items-center space-x-3">
              <Terminal className="h-4 w-4 text-accent-purple-light" />
              <div className="text-left">
                <h3 className="text-xs font-bold text-text-primary uppercase tracking-wider">Thought Stream Terminal</h3>
                <span className="text-[10px] text-text-secondary">Reviewing raw agent logs and calculations</span>
              </div>
            </div>
            {progress === 100 && (
              <motion.div 
                initial={{ opacity: 0, scale: 0.9 }}
                animate={{ opacity: 1, scale: 1 }}
                className="px-3 py-1 rounded bg-success/15 border border-success/30 text-success text-[10px] font-bold flex items-center space-x-1"
              >
                <span>REPORT SECURED</span>
                <ArrowRight className="h-3 w-3 animate-pulse" />
              </motion.div>
            )}
          </div>

          {/* Terminal Logs Content Area */}
          <div className="flex-1 overflow-y-auto p-6 space-y-4 font-mono text-xs text-left">
            <AnimatePresence initial={false}>
              {thoughts.length === 0 && (
                <div className="flex items-center justify-center h-full text-text-muted space-x-2 text-xs">
                  <span className="h-2 w-2 rounded-full bg-accent-purple animate-ping" />
                  <span>Connecting to agent stream...</span>
                </div>
              )}
              
              {thoughts.map((t, idx) => {
                const isTool = t.type === "tool";
                const isMsg = t.type === "message";
                const isError = t.type === "error";
                
                // Customize print formatting
                if (isTool) {
                  return (
                    <motion.div 
                      key={idx}
                      initial={{ opacity: 0, y: 10 }}
                      animate={{ opacity: 1, y: 0 }}
                      className="p-3 bg-bg-primary/95 border border-border-subtle rounded-lg text-accent-purple-light overflow-x-auto my-2"
                    >
                      <span className="text-text-muted block text-[10px] uppercase font-bold tracking-wider mb-1">Tool Execution Call</span>
                      {t.text}
                    </motion.div>
                  );
                }

                if (isMsg) {
                  return (
                    <motion.div 
                      key={idx}
                      initial={{ opacity: 0, y: 10 }}
                      animate={{ opacity: 1, y: 0 }}
                      className="p-3 bg-accent-purple/5 border border-accent-purple/20 rounded-lg text-text-primary flex items-start space-x-2.5 my-2"
                    >
                      <MessageSquare className="h-4 w-4 text-accent-purple-light flex-shrink-0 mt-0.5" />
                      <div>
                        <span className="text-text-secondary block text-[10px] uppercase font-bold tracking-wider mb-1">Inter-Agent Comm</span>
                        {t.text}
                      </div>
                    </motion.div>
                  );
                }

                if (isError) {
                  return (
                    <motion.div 
                      key={idx}
                      initial={{ opacity: 0, y: 10 }}
                      animate={{ opacity: 1, y: 0 }}
                      className="p-3 bg-error/5 border border-error/20 rounded-lg text-error my-2"
                    >
                      <span className="block text-[10px] uppercase font-bold tracking-wider mb-1">Pipeline Exception</span>
                      {t.text}
                    </motion.div>
                  );
                }

                // Regular thought lines
                return (
                  <motion.div 
                    key={idx}
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    className="text-text-secondary leading-relaxed transition-all whitespace-pre-wrap pl-4 border-l border-border-default hover:border-accent-purple/20"
                  >
                    {t.text}
                  </motion.div>
                );
              })}
            </AnimatePresence>
            <div ref={feedEndRef} />
          </div>
        </div>
      </div>
    </div>
  );
}
