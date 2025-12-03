import os
from typing import List
from pydantic import BaseModel
from google.adk.agents.llm_agent import Agent
from google.adk.tools.function_tool import FunctionTool


# ============================================================
#                     INPUT / OUTPUT SCHEMAS
# ============================================================

class Component(BaseModel):
    name: str
    category: str
    file_path: str


class StaticConnection(BaseModel):
    from_component: str
    to_component: str
    reason: str


class StaticDiagram(BaseModel):
    nodes: List[str]
    edges: List[StaticConnection]


class StaticDiagramInput(BaseModel):
    components: List[Component]


class StaticDiagramOutput(BaseModel):
    nodes: List[str]
    edges: List[StaticConnection]


# ============================================================
#                            TOOLS
# ============================================================

def read_file(path: str) -> str:
    """Returns file content safely."""
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()
    except:
        return ""


# runtime list because LLM will populate them
NODES = []
EDGES = []


def add_node(name: str):
    """Add a component node if not already added."""
    if name not in NODES:
        NODES.append(name)
    return {"added": name}


def add_static_edge(from_component: str, to_component: str, reason: str):
    """Record an LLM-identified static dependency."""
    EDGES.append(
        {
            "from_component": from_component,
            "to_component": to_component,
            "reason": reason,
        }
    )
    return {"added_edge": True}


read_file_tool = FunctionTool(read_file)
add_node_tool = FunctionTool(add_node)
add_static_edge_tool = FunctionTool(add_static_edge)


# ============================================================
#                        AGENT DEFINITION
# ============================================================

static_diagram_builder_agent = Agent(
    model="gemini-2.5-flash",
    name="static_diagram_builder_agent",
    description="Builds a static dependency graph between components by analyzing file imports and references.",
    tools=[read_file_tool, add_node_tool, add_static_edge_tool],
    instruction="""
You are the Static Diagram Builder Agent.

You will receive a list of components.
For EACH component:
  1. Call read_file(file_path) to fetch the content.
  2. Analyze imports, class usage, function calls, cross-file references.
  3. For every detected dependency:
        - Call add_node(component_name)
        - Call add_static_edge(from_component, to_component, reason)
  4. Only use tools to declare findings.
  5. After finishing all files, output:

{
  "static_diagram_output": {
    "nodes": [...],
    "edges": [...]
  }
}

Rules:
- Never guess dependencies without evidence in file content.
- Reason must be: "import", "function_call", "class_reference", or "unknown".
- Do NOT include commentary — only structured JSON with the static_diagram_output wrapper.
""",
    input_schema=StaticDiagramInput,
    output_schema=StaticDiagramOutput,
)


root_agent = static_diagram_builder_agent
