import os
from typing import List, Optional, Dict, Any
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
    status: str  # "ok" | "error"
    timestamp: Optional[str] = None
    message: Optional[str] = None

class ExecutionPath(BaseModel):
    steps: List[ExecutionStep]

class RuntimeConnection(BaseModel):
    from_component: str
    to_component: str
    protocol: str
    detail: Optional[str] = None

class RuntimeGraph(BaseModel):
    connections: List[RuntimeConnection]

class StaticConnection(BaseModel):
    from_component: str
    to_component: str
    reason: str

class StaticDiagram(BaseModel):
    nodes: List[str]
    edges: List[StaticConnection]

class Component(BaseModel):
    name: str
    category: Optional[str] = None
    file_path: Optional[str] = None

class RootCauseInput(BaseModel):
    """
    Primary input for root cause agent.
    - execution_path: structured steps from trace_parser_agent
    - runtime_graph: runtime communications inferred
    - static_diagram: static import/call graph
    - components: list of discovered components
    - raw_logs_file: optional file:///... path to the original logs (agent may read for evidence)
    - context: optional free-form context (service name, recent deploy message, env)
    """
    execution_path: Optional[ExecutionPath] = None
    runtime_graph: Optional[RuntimeGraph] = None
    static_diagram: Optional[StaticDiagram] = None
    components: Optional[List[Component]] = None
    raw_logs_file: Optional[str] = None
    context: Optional[str] = None
    max_evidence_lines: Optional[int] = 8

class RootCauseReport(BaseModel):
    root_cause: str
    fix_suggestion: str
    severity: str              # "low" | "medium" | "high" | "critical"
    culprit_component: Optional[str] = None
    confidence: float          # 0.0 - 1.0
    evidence: List[str]        # short lines pulled from logs/steps supporting the conclusion

# ============================================================
#                         TOOLS
# ============================================================

def fetch_file(path_or_file_url: str, max_bytes: int = 200_000) -> str:
    """
    Read a file from disk. Accepts:
      - raw Windows/Unix path e.g. C:\path\to\file.txt
      - file:// URL (file:///C:/path/to/file.txt)
    Returns up to max_bytes characters (truncated safely).
    """
    path = path_or_file_url
    if path.startswith("file://"):
        path = path[len("file://"):]
    # normalize Windows leading slash from file://C:/...
    if os.name == "nt" and path.startswith("/"):
        path = path.lstrip("/")
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as fh:
            return fh.read(max_bytes)
    except Exception as e:
        return f"[error: cannot read file {path!r}: {str(e)}]"

def extract_evidence_from_execution_path(execution_path: Dict[str, Any], max_lines: int = 8) -> List[str]:
    """
    Small deterministic helper to return textual evidence lines from execution_path.
    We keep this minimal — the LLM is expected to reason. This helper simply formats steps.
    """
    if not execution_path or "steps" not in execution_path:
        return []
    lines = []
    for s in execution_path["steps"][:max_lines]:
        timestamp = s.get("timestamp") or ""
        comp = s.get("component") or "unknown"
        desc = s.get("description") or ""
        status = s.get("status") or ""
        lines.append(f"{timestamp} {comp}: {desc} [{status}]".strip())
    return lines

# Wrap as FunctionTools so ADK flows can call them
fetch_file_tool = FunctionTool(fetch_file)
extract_evidence_tool = FunctionTool(extract_evidence_from_execution_path)

# ============================================================
#                    AGENT DEFINITION
# ============================================================

root_cause_agent = Agent(
    model="gemini-2.5-flash",
    name="root_cause_agent",
    description="Diagnoses root cause from execution path, runtime graph, static diagram and optional raw logs. Returns structured RootCauseReport.",
    tools=[
        fetch_file_tool,
        extract_evidence_tool,
    ],
    instruction="""
You are the Root Cause Diagnosis Agent.

INPUT (RootCauseInput) JSON:
{
  // optional structured inputs (prefer these)
  "execution_path": { "steps": [ { "id": "...", "component": "...", "description": "...", "status":"ok|error", "timestamp":"...", "message":"..." }, ... ] },
  "runtime_graph": { "connections": [ { "from_component": "...", "to_component":"...", "protocol":"...", "detail":"..." } ] },
  "static_diagram": { "nodes": [...], "edges":[ { "from_component":"...", "to_component":"...", "reason":"..."} ] },
  "components": [ { "name":"...", "category":"...", "file_path":"..." }, ... ],
  // optional
  "raw_logs_file": "file:///C:/path/to/logs.txt",
  "context": "optional text (deployment, commit, env, etc.)",
  "max_evidence_lines": 8
}

TASK (LLM-first; DO NOT hardcode rules):
1. Use ONLY the structured inputs and optional raw_logs_file content (if provided) to form a diagnosis.
   - Prefer execution_path as primary signal (error steps, timestamps, messages).
   - Use runtime_graph and static_diagram to reason about which component(s) likely caused the failure.
   - If raw_logs_file is provided, call fetch_file(path) to read it and use lines as supplementary evidence.
   - You MAY call extract_evidence_from_execution_path(execution_path, max_lines) to get a short list of formatted evidence lines to cite.
2. Produce exactly the JSON matching this format:
{
  "root_cause_analysis_output": {
    "root_cause": "<concise paragraph explaining root cause>",
    "fix_suggestion": "<concise actionable fix or triage steps>",
    "severity": "low|medium|high|critical",
    "culprit_component": "<component name if determinable, otherwise null>",
    "confidence": <float 0.0-1.0>,
    "evidence": [ "<line1>", "<line2>", ... ]
  }
}
3. Evidence should contain up to `max_evidence_lines` items. Each evidence item must be a short text line taken verbatim or near-verbatim from execution_path steps or raw logs.
4. Confidence must be justified in the root_cause text (briefly) but returned as a numeric 0.0-1.0.
5. Do NOT include any extra fields or explanatory text. Output pure JSON only with the root_cause_analysis_output wrapper.

PRIORITIES FOR LLM REASONING:
- If an execution step has status "error", prefer that step as starting point.
- Use timestamps and surrounding steps to determine propagation (e.g., DB error leading to auth failure).
- Cross-check with runtime_graph/static_diagram: if an error step is in component A and runtime_graph shows A -> B calls, determine whether failure is local (A) or a downstream effect.
- If logs show retry loops or timeouts in external systems (SMTP, DB), mark severity accordingly and suggest immediate triage (increase timeouts, check upstream service).
""",
    input_schema=RootCauseInput,
    output_schema=RootCauseReport,
)

# required by ADK loader
root_agent = root_cause_agent
