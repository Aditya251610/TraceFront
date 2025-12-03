import os
from typing import List, Optional
from pydantic import BaseModel
from google.adk.agents.llm_agent import Agent
from google.adk.tools.function_tool import FunctionTool

# ============================================================
#                        SCHEMAS
# ============================================================

class Component(BaseModel):
    name: str
    category: str
    file_path: str


class CodebaseFile(BaseModel):
    path: str
    content: str
    language: Optional[str] = None
    file_type: Optional[str] = "unknown"


class RuntimeConnection(BaseModel):
    from_component: str
    to_component: str
    protocol: str
    detail: Optional[str] = None


class RuntimeGraph(BaseModel):
    connections: List[RuntimeConnection]


class RuntimeCommInput(BaseModel):
    components: List[Component]
    files: List[CodebaseFile]


# ============================================================
#                       TOOLS
# ============================================================

def get_file_content(path: str) -> str:
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()
    except:
        return ""


def list_component_names(components: List[Component]) -> List[str]:
    return [c.name for c in components]


get_file_content_tool = FunctionTool(get_file_content)
list_components_tool = FunctionTool(list_component_names)


# ============================================================
#                     AGENT
# ============================================================

runtime_comm_agent = Agent(
    model="gemini-2.5-flash",
    name="runtime_comm_agent",
    description="Analyzes runtime communication patterns between components.",
    tools=[
        get_file_content_tool,
        list_components_tool,
    ],
    instruction="""
You receive:
- components[] (name, category, file_path)
- files[] (path, content, language, file_type)

Steps:
1. Analyze each file's content.
2. Identify any runtime communication:
   - HTTP calls
   - DB queries
   - gRPC client calls
   - Internal service calls
3. Map each communication to the correct component names.
4. Output ONLY JSON in this format:

{
  "runtime_comm_output": {
    "connections": [
      {
        "from_component": "...",
        "to_component": "...",
        "protocol": "http/db/grpc/internal",
        "detail": "..."
      }
    ]
  }
}

No explanation. No dialogue. Only JSON with the runtime_comm_output wrapper.
""",
    input_schema=RuntimeCommInput,
    output_schema=RuntimeGraph,
)

root_agent = runtime_comm_agent
