import os
from typing import List, Optional
from pydantic import BaseModel
from google.adk.agents.llm_agent import Agent
from google.adk.tools.function_tool import FunctionTool

# ============================================================
#                        SCHEMAS
# ============================================================

class ExecutionStep(BaseModel):
    id: str
    component: str
    description: str
    status: str                     # "ok" or "error"
    timestamp: Optional[str] = None
    message: Optional[str] = None


class ExecutionPath(BaseModel):
    steps: List[ExecutionStep]


class TraceParserInput(BaseModel):
    # Either raw_logs (direct text) OR log_file_url (local path transformed to URL by caller) may be provided.
    raw_logs: Optional[str] = None
    log_file_url: Optional[str] = None
    components: Optional[List[str]] = None  # list of component names to ground parsing (optional)


# ============================================================
#                        TOOLS
# ============================================================

def fetch_log_file(url: str) -> str:
    """
    Fetches the file content for a given local-path-as-url.
    The ADK caller / wrapper may transform a local path into a 'file://' URL,
    but here we accept a path-like string and read it.
    """
    # Accept both 'file://C:/...' and raw Windows path strings.
    path = url
    if path.startswith("file://"):
        path = path[len("file://"):]
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()
    except Exception:
        return ""


fetch_log_file_tool = FunctionTool(fetch_log_file)


# ============================================================
#                     AGENT DEFINITION
# ============================================================

trace_parser_agent = Agent(
    model="gemini-2.5-flash",
    name="trace_parser_agent",
    description="Parses raw runtime trace logs into a structured ExecutionPath (no regex — LLM reasoning only).",
    tools=[
        fetch_log_file_tool,
    ],
    instruction="""
You are the Trace Parser Agent.

IMPORTANT: Do NOT use regex, heuristics, or hardcoded parsing rules. Use your LLM reasoning and understanding of runtime traces to interpret the logs, sequence events, and map them to components.

INPUT (one of):
- { "raw_logs": "<text>", "components": ["a","b"] }
- { "log_file_url": "<file path or file://...>", "components": ["a","b"] }

If log_file_url is provided, call the fetch_log_file(url) tool to retrieve the log text.

TASK (high level):
1. Read the raw logs (directly or via fetch_log_file).
2. Reason about the logs holistically:
   - Identify discrete events/lines that represent steps.
   - Infer which component produced each event. If a components list is provided, prefer those names; otherwise infer component names from natural language and context.
   - Determine a human-readable description for each step.
   - Infer status: "ok" when the line indicates normal progress, "error" when it indicates failures/exceptions; if ambiguous, choose "ok" unless context indicates an error.
   - Extract a timestamp if present; if different timestamp formats appear, preserve them as strings (do NOT normalize numerically unless clear).
   - Extract a short error message for error steps (if present).
   - Order steps by their natural chronological order based on timestamps or implied sequence in the log.

OUTPUT:
Return ONLY a JSON object exactly matching this format:

{
  "trace_parser_output": {
    "steps": [
      {
        "id": "step_1",
        "component": "auth_service",
        "description": "received login request for user alice",
        "status": "ok",
        "timestamp": "2025-11-24 12:30:12.123",
        "message": null
      },
      ...
    ]
  }
}

RULES (must follow):
- No explanatory text, no commentary — output pure JSON only with the trace_parser_output wrapper.
- Do NOT use regex or mention regex in your output or internal reasoning.
- Keep descriptions concise (1–2 short sentences).
- Use stable, sequential step ids like "step_1", "step_2", ...
- If a component cannot be confidently determined, set component to "unknown" and still include the step.

Be careful to rely on your understanding of logs and program execution semantics rather than fixed string patterns.
""",
    input_schema=TraceParserInput,
    output_schema=ExecutionPath,
)

# Required by ADK loader
root_agent = trace_parser_agent
