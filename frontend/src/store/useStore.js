import { create } from "zustand";

const initialAgentState = {
  resume_agent: { name: "Resume claim Extractor", status: "WAITING", confidence: null, duration: null },
  code_analyst: { name: "Code Analyst", status: "WAITING", confidence: null, duration: null },
  behavior_analyst: { name: "Behavior Analyst", status: "WAITING", confidence: null, duration: null },
  problem_solving: { name: "Problem Solving", status: "WAITING", confidence: null, duration: null },
  low_confidence_subagent: { name: "Focused Sub-Agent", status: "WAITING", confidence: null, duration: null },
  adversarial: { name: "Adversarial Agent", status: "WAITING", confidence: null, duration: null },
  critic: { name: "Critic Agent", status: "WAITING", confidence: null, duration: null },
  report_agent: { name: "Report Agent", status: "WAITING", confidence: null, duration: null },
};

export const useStore = create((set) => ({
  // Auth state
  user: null,
  token: null,
  setSession: (user, token) => set({ user, token }),
  clearSession: () => set({ user: null, token: null }),
  
  // Pipeline status
  sessionId: null,
  sessionStatus: "idle", // idle, running, complete, failed
  progress: 0,
  estimatedTime: 65,
  agents: { ...initialAgentState },
  thoughts: [], // List of { agent_id, text, type }
  reportData: null,
  errorMessage: "",
  
  setSessionId: (sessionId) => set({ sessionId, sessionStatus: "running" }),
  
  setProgress: (progress) => set({ progress }),
  setEstimatedTime: (time) => set({ estimatedTime: time }),
  setReportData: (reportData) => set({ reportData, sessionStatus: "complete", progress: 100 }),
  setErrorMessage: (msg) => set({ errorMessage: msg, sessionStatus: "failed" }),
  
  addThought: (agentId, text, type = "thought") => set((state) => {
    // If the last thought is for the same agent and same type, merge it to prevent text flickering
    const lastIdx = state.thoughts.length - 1;
    if (lastIdx >= 0 && state.thoughts[lastIdx].agent_id === agentId && state.thoughts[lastIdx].type === type) {
      const updated = [...state.thoughts];
      updated[lastIdx] = {
        ...updated[lastIdx],
        text: updated[lastIdx].text + text
      };
      return { thoughts: updated };
    }
    
    return {
      thoughts: [...state.thoughts, { agent_id: agentId, text, type, timestamp: new Date().toISOString() }]
    };
  }),
  
  updateAgent: (agentId, fields) => set((state) => {
    if (!state.agents[agentId]) return {};
    
    // Auto-update overall progress based on agent lifecycle milestones
    let progressAdjustment = 0;
    if (fields.status === "DONE" && state.agents[agentId].status !== "DONE") {
      // 8 agent steps. Each completion increases progress by ~12%
      const completedCount = Object.keys(state.agents).filter(
        (k) => (k === agentId ? true : state.agents[k].status === "DONE")
      ).length;
      progressAdjustment = Math.min(95, Math.round((completedCount / 8) * 100));
    }
    
    return {
      agents: {
        ...state.agents,
        [agentId]: {
          ...state.agents[agentId],
          ...fields
        }
      },
      ...(progressAdjustment > 0 ? { progress: progressAdjustment } : {})
    };
  }),
  
  resetPipeline: () => set({
    sessionId: null,
    sessionStatus: "idle",
    progress: 0,
    estimatedTime: 65,
    agents: JSON.parse(JSON.stringify(initialAgentState)),
    thoughts: [],
    reportData: null,
    errorMessage: ""
  })
}));
