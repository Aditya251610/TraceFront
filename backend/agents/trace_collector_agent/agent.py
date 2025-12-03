import os
from typing import List, Dict, Optional
from pydantic import BaseModel
from google.adk.agents.llm_agent import Agent
from google.adk.tools.function_tool import FunctionTool

# ============================================================
#                        SCHEMAS
# ============================================================

class LogSource(BaseModel):
    """
    A single log source descriptor.
    type: 'file' | 'stdout' | 'docker' | 'url' (llm can ignore unsupported)
    url: path or identifier (for file use local path or file://...).
    description: optional human text to explain this source.
    """
    type: str
    url: str
    description: Optional[str] = None


class TraceCollectorInput(BaseModel):
    """
    sources: preferred sources in priority order. If omitted, agent will ask the user (LLM flow).
    tail_lines: if provided, tools should only read the last N lines for 'file' sources.
    """
    sources: Optional[List[LogSource]] = None
    tail_lines: Optional[int] = None
    max_bytes: Optional[int] = 200_000  # safety cap on total returned bytes


class RawLogsOutput(BaseModel):
    raw_logs: str


# ============================================================
#                         TOOLS
# ============================================================

def fetch_file(path_or_file_url: str, max_bytes: int = 200_000) -> str:
    """
    Read a file from disk. Accepts either:
      - raw Windows/Unix path, e.g. C:\path\to\file.txt
      - file:// URL (file:///C:/path/to/file.txt)
    Returns up to max_bytes characters (truncated safely).
    """
    path = path_or_file_url
    if path.startswith("file://"):
        path = path[len("file://"):]

    try:
        # normalize Windows leading slash from file://C:/...
        if os.name == "nt" and path.startswith("/"):
            # remove leading slash if present (file:///C:/...)
            path = path.lstrip("/")
        with open(path, "r", encoding="utf-8", errors="ignore") as fh:
            data = fh.read(max_bytes)
            return data
    except Exception as e:
        # Return an informative but short note (LLM may use this)
        return f"[error: cannot read file {path!r}: {str(e)}]"


def tail_file(path_or_file_url: str, lines: int = 200, max_bytes: int = 200_000) -> str:
    """
    Efficiently read the last `lines` lines from a local file.
    Falls back to reading whole file (bounded by max_bytes) if seeking fails.
    """
    path = path_or_file_url
    if path.startswith("file://"):
        path = path[len("file://"):]

    try:
        if os.name == "nt" and path.startswith("/"):
            path = path.lstrip("/")
        # Try to read safely backwards
        with open(path, "rb") as fh:
            fh.seek(0, os.SEEK_END)
            size = fh.tell()
            block_size = 1024
            data = bytearray()
            blocks = 0
            while size > 0 and blocks < 1024:
                read_size = min(block_size, size)
                fh.seek(size - read_size)
                data[0:0] = fh.read(read_size)
                size -= read_size
                blocks += 1
                if data.count(b"\n") >= lines + 1 or len(data) > max_bytes:
                    break
            text = data.decode("utf-8", errors="ignore")
            lines_list = text.splitlines()
            last_lines = "\n".join(lines_list[-lines:])
            # ensure we don't exceed max_bytes
            return last_lines[:max_bytes]
    except Exception:
        # fallback
        return fetch_file(path_or_file_url, max_bytes=max_bytes)


def join_logs(chunks: List[Dict[str, str]], max_bytes: int = 200_000) -> str:
    """
    Merge multiple log chunks (each dict: {"source": "...", "content": "..."}) into a single raw string.
    Adds lightweight source markers so downstream agents can map back if needed.
    Enforces total size cap.
    """
    parts = []
    total = 0
    for c in chunks:
        header = f"--- BEGIN SOURCE: {c.get('source','unknown')} ---\n"
        footer = f"\n--- END SOURCE: {c.get('source','unknown')} ---\n"
        body = c.get("content", "")
        piece = header + body + footer
        # truncate piece if it would exceed budget
        remaining = max_bytes - total
        if remaining <= 0:
            break
        if len(piece) > remaining:
            piece = piece[:remaining]
        parts.append(piece)
        total += len(piece)
    return "\n".join(parts)


# wrap as FunctionTool so LLM-flow can call them
fetch_file_tool = FunctionTool(fetch_file)
tail_file_tool = FunctionTool(tail_file)
join_logs_tool = FunctionTool(join_logs)


# ============================================================
#                      AGENT DEFINITION
# ============================================================

trace_collector_agent = Agent(
    model="gemini-2.5-flash",
    name="trace_collector_agent",
    description="Collects runtime logs from provided sources (files, stdout, docker, URLs) and merges them into a single raw_logs string for parsing.",
    tools=[
        fetch_file_tool,
        tail_file_tool,
        join_logs_tool,
    ],
    instruction="""
You are the Trace Collector Agent.

INPUT (TraceCollectorInput):
{
  "sources": [
    { "type": "file",   "url": "file:///C:/path/to/log.txt", "description": "app logfile" },
    { "type": "docker", "url": "container_name", "description": "docker logs" },
    ...
  ],
  "tail_lines": 200,
  "max_bytes": 200000
}

TASK (LLM-first, no hardcoded parsing rules):
1. If `sources` is provided, use them in the given order to collect logs. If not provided, ask the user (the interactive ADK flow) which source to use.
2. For each source:
   - Prefer `tail_file` for 'file' sources when tail_lines is set; otherwise use `fetch_file`.
   - For unsupported types (docker, stdout, url), explain quickly (in your internal reasoning) and attempt to fetch if possible; if not possible, add a short error note for that source (the tools will be used where available).
   - When reading, respect `max_bytes` and do not exceed it.
3. Use `join_logs(chunks, max_bytes)` to merge collected pieces into a single `raw_logs` string. Include lightweight source markers (join_logs does this).
4. Output EXACT JSON matching this format:
   {
     "trace_collection_output": {
       "raw_logs": "<merged logs here>"
     }
   }

RULES:
- Do not return any explanatory text: output pure JSON only with the trace_collection_output wrapper.
- Use the provided tools for file reads: fetch_file(path) and tail_file(path, lines).
- If a file cannot be read, include the small error note returned by the tool but still continue collecting other sources.
- Keep result size under max_bytes.
""",
    input_schema=TraceCollectorInput,
    output_schema=RawLogsOutput,
)

# required by ADK loader
root_agent = trace_collector_agent
