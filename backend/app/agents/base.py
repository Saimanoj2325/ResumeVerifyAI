import asyncio
import json
import re
import time
from typing import Dict, Any, List, Callable, Optional
from groq import AsyncGroq
from app.config import settings
from app.utils.logging import logger
from app.agents.state import AgentState

# SSE Helper to push events to active queues
# We will define a global active streams dictionary in the API layer,
# but can import and put events into it here.
active_sse_queues: Dict[str, asyncio.Queue] = {}

async def publish_sse_event(session_id: str, event_type: str, data: Dict[str, Any]):
    """Pushes an SSE event into the queue of a listening client if connected."""
    if session_id in active_sse_queues:
        await active_sse_queues[session_id].put({
            "event": event_type,
            "data": {
                **data,
                "session_id": session_id,
                "timestamp": datetime_iso()
            }
        })

def datetime_iso() -> str:
    import datetime
    return datetime.datetime.utcnow().isoformat() + "Z"


class BaseAgent:
    """
    Asynchronous ReAct loop agent wrapper using Groq API and LLama 3 70B.
    """
    def __init__(
        self,
        agent_id: str,
        agent_name: str,
        system_prompt: str,
        tools: Dict[str, Callable]
    ):
        self.agent_id = agent_id
        self.agent_name = agent_name
        self.system_prompt = system_prompt
        self.tools = tools
        # Initialize Groq client
        self.client = AsyncGroq(api_key=settings.GROQ_API_KEY)

    async def execute_tool(self, tool_name: str, arguments: Dict[str, Any]) -> str:
        """Invokes a registered tool dynamically."""
        if tool_name not in self.tools:
            return f"Error: Tool '{tool_name}' is not registered for this agent."
        
        tool_func = self.tools[tool_name]
        try:
            # Check if tool is async
            if asyncio.iscoroutinefunction(tool_func):
                result = await tool_func(**arguments)
            else:
                result = tool_func(**arguments)
            
            # Format output as string
            if isinstance(result, (dict, list)):
                return json.dumps(result, ensure_ascii=False, indent=2)
            return str(result)
        except Exception as e:
            logger.error("agent_tool_failed", agent=self.agent_id, tool=tool_name, error=str(e))
            return f"Error executing tool {tool_name}: {str(e)}"

    async def call_llm_with_backoff(self, messages: List[Dict[str, str]], stream: bool = True) -> Any:
        """Calls Groq with exponential backoff on rate limits."""
        # Use qwen3.8-27b – the most capable chat model available on this Groq account
        model_id = "qwen/qwen3.8-27b"
        max_retries = 3
        backoff = 2.0
        
        for attempt in range(max_retries):
            try:
                response = await self.client.chat.completions.create(
                    model=model_id,
                    messages=messages,
                    temperature=0.1,
                    stream=stream
                )
                return response
            except Exception as e:
                # Check for rate limit status (429)
                err_msg = str(e)
                if "429" in err_msg or "rate limit" in err_msg.lower():
                    sleep_time = backoff ** attempt
                    logger.warning("groq_rate_limit_backoff", agent=self.agent_id, sleep_seconds=sleep_time, attempt=attempt)
                    await asyncio.sleep(sleep_time)
                else:
                    raise e
        # Final attempt
        return await self.client.chat.completions.create(
            model=model_id,
            messages=messages,
            temperature=0.1,
            stream=stream
        )

    async def run(
        self,
        task: str,
        state: AgentState,
        max_steps: int = 8
    ) -> Dict[str, Any]:
        """
        Executes the ReAct loop: Think -> Tool Call -> Observation -> Repeat.
        """
        session_id = state.get("session_id", "local")
        start_time = time.time()

        # Emit start event
        await publish_sse_event(session_id, "agent_started", {
            "agent_id": self.agent_id,
            "agent_name": self.agent_name
        })

        history: List[Dict[str, str]] = []
        step = 0
        conclusion_data = {}
        confidence = 0.5
        missing_evidence = []

        while step < max_steps:
            step += 1
            
            # 1. Compile prompt context
            prompt_context = self.system_prompt + "\n\n"
            prompt_context += f"Task to accomplish:\n{task}\n\n"
            
            # Format history for ReAct instructions
            react_history_str = ""
            for h in history:
                react_history_str += f"{h['role'].capitalize()}: {h['content']}\n"
                
            prompt_context += (
                "You must strictly follow this ReAct format at each step:\n"
                "Thought: <your step-by-step reasoning process>\n"
                "Call: <tool_name>(<json_arguments_only>)\n"
                "OR\n"
                "Thought: <reasoning>\n"
                "Conclusion: <json_structured_final_findings>\n"
                "Confidence: <float between 0.0 and 1.0>\n"
                "Missing Evidence: [<list_of_missing_evidence_strings>]\n\n"
            )
            
            # List available tools
            tool_signatures = []
            for name, func in self.tools.items():
                tool_signatures.append(f"- {name}: {func.__doc__.strip() if func.__doc__ else 'No description'}")
            
            prompt_context += "Available Tools:\n" + "\n".join(tool_signatures) + "\n\n"
            
            if react_history_str:
                prompt_context += f"Conversation history so far:\n{react_history_str}\n"

            messages = [
                {"role": "system", "content": prompt_context},
                {"role": "user", "content": "Proceed with your next ReAct step."}
            ]

            # 2. Call LLM with streaming to emit thoughts
            logger.info("agent_react_step_start", agent=self.agent_id, step=step)
            
            full_response_text = ""
            current_thought = ""
            streaming_thought = False

            try:
                stream_resp = await self.call_llm_with_backoff(messages, stream=True)
                async for chunk in stream_resp:
                    delta = chunk.choices[0].delta.content or ""
                    full_response_text += delta
                    
                    # We stream the reasoning (thought) portion in real-time to the frontend
                    # Simple heuristic: stream everything after "Thought:" up until we detect "Call:" or "Conclusion:"
                    if "Thought:" in full_response_text:
                        # Extract the thought content
                        thought_idx = full_response_text.find("Thought:")
                        rest = full_response_text[thought_idx + len("Thought:"):]
                        
                        # Stop streaming if we encounter the action separators
                        if "Call:" in rest:
                            rest = rest[:rest.find("Call:")].strip()
                            streaming_thought = False
                        elif "Conclusion:" in rest:
                            rest = rest[:rest.find("Conclusion:")].strip()
                            streaming_thought = False
                        else:
                            streaming_thought = True
                        
                        if streaming_thought and rest != current_thought:
                            new_text = rest[len(current_thought):]
                            current_thought = rest
                            if new_text.strip():
                                await publish_sse_event(session_id, "agent_thought", {
                                    "agent_id": self.agent_id,
                                    "text": new_text
                                })
            except Exception as e:
                logger.error("agent_llm_call_failed", agent=self.agent_id, error=str(e))
                await publish_sse_event(session_id, "agent_failed", {
                    "agent_id": self.agent_id,
                    "reason": f"Groq API call failed: {str(e)}"
                })
                return {"status": "failed", "error": str(e)}

            logger.info("agent_react_step_done", agent=self.agent_id, step=step)

            # Strip Qwen / DeepSeek <think>...</think> reasoning blocks before parsing
            cleaned_text = re.sub(r'<think>.*?</think>', '', full_response_text, flags=re.DOTALL).strip()
            if not cleaned_text:
                cleaned_text = full_response_text

            # 3. Parse Action (Call or Conclusion)
            call_match = re.search(r'Call:\s*(\w+)\((.*)\)', cleaned_text, re.DOTALL)
            conclusion_match = re.search(r'Conclusion:\s*(.*?)(?=\nConfidence:|\Z)', cleaned_text, re.DOTALL)

            if call_match:
                tool_name = call_match.group(1)
                args_str = call_match.group(2).strip()
                
                # Parse arguments JSON safely
                try:
                    arguments = json.loads(args_str) if args_str else {}
                except json.JSONDecodeError:
                    try:
                        fixed_args = args_str.replace("'", '"')
                        arguments = json.loads(fixed_args)
                    except Exception:
                        arguments = {}
                        logger.warning("agent_arguments_parse_failed", agent=self.agent_id, raw=args_str)

                # Emit tool call event
                await publish_sse_event(session_id, "agent_tool_call", {
                    "agent_id": self.agent_id,
                    "tool_name": tool_name,
                    "input_summary": str(arguments)[:150]
                })

                # Execute tool
                observation = await self.execute_tool(tool_name, arguments)
                
                # Append to history
                history.append({
                    "role": "assistant",
                    "content": f"Thought: {current_thought}\nCall: {tool_name}({json.dumps(arguments)})"
                })
                history.append({
                    "role": "user",
                    "content": f"Observation: {observation}"
                })
                
            else:
                # Try finding Conclusion: or raw JSON in cleaned_text
                raw_conclusion = None
                if conclusion_match:
                    raw_conclusion = conclusion_match.group(1).strip()
                else:
                    # Fallback: check if cleaned_text contains a json block ```json ... ``` or { ... }
                    json_block_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', cleaned_text, re.DOTALL)
                    if json_block_match:
                        raw_conclusion = json_block_match.group(1).strip()
                    else:
                        curly_match = re.search(r'(\{[\s\S]*\})', cleaned_text)
                        if curly_match:
                            raw_conclusion = curly_match.group(1).strip()

                if raw_conclusion:
                    # Clean markdown ticks if present
                    raw_conclusion = re.sub(r'^```(?:json)?', '', raw_conclusion).strip()
                    raw_conclusion = re.sub(r'```$', '', raw_conclusion).strip()

                    try:
                        conclusion_data = json.loads(raw_conclusion)
                    except json.JSONDecodeError:
                        si = raw_conclusion.find('{')
                        ei = raw_conclusion.rfind('}')
                        if si != -1 and ei != -1:
                            try:
                                conclusion_data = json.loads(raw_conclusion[si:ei+1])
                            except Exception:
                                conclusion_data = {"raw_text_findings": raw_conclusion}
                        else:
                            conclusion_data = {"raw_text_findings": raw_conclusion}

                    # Parse confidence & missing evidence
                    conf_match = re.search(r'Confidence:\s*([0-9\.]+)', cleaned_text)
                    if conf_match:
                        try:
                            confidence = float(conf_match.group(1))
                        except Exception:
                            pass

                    missing_match = re.search(r'Missing Evidence:\s*(\[.*\])', cleaned_text, re.DOTALL)
                    if missing_match:
                        try:
                            missing_evidence = json.loads(missing_match.group(1).strip())
                        except Exception:
                            pass

                    # We have reached a conclusion, break the loop
                    break

                # If LLM didn't format correctly and no JSON found, warn and steer back
                logger.warning("agent_invalid_react_format", agent=self.agent_id, raw_output=full_response_text[:300])
                history.append({
                    "role": "assistant",
                    "content": full_response_text
                })
                history.append({
                    "role": "user",
                    "content": "System Warning: Your output did not contain 'Call: <tool_name>(<args>)' or 'Conclusion: <json_data>'. Please follow the formatting rules strictly."
                })

        # Calculate duration
        duration_ms = int((time.time() - start_time) * 1000)

        # Emit done event
        await publish_sse_event(session_id, "agent_done", {
            "agent_id": self.agent_id,
            "confidence": confidence,
            "duration_ms": duration_ms
        })

        return {
            "status": "success",
            "findings": conclusion_data,
            "confidence": confidence,
            "missing_evidence": missing_evidence,
            "duration_ms": duration_ms
        }
