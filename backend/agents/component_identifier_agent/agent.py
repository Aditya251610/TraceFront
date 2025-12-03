from typing import List
from pydantic import BaseModel
from google.adk.agents.llm_agent import Agent
from google.adk.tools.function_tool import FunctionTool

# ============================================================
#                     INPUT / OUTPUT SCHEMAS
# ============================================================

class ComponentIdentifierInput(BaseModel):
    files: List[dict]   # path, content, language, file_type (from crawler)


class IdentifiedComponent(BaseModel):
    name: str
    file_path: str
    category: str   # controller, service, db, middleware, client, model, util, config, entity, router, unknown


class ComponentIdentifierOutput(BaseModel):
    components: List[IdentifiedComponent]


# ============================================================
#                     TOOL (OPTIONAL)
# ============================================================

def read_file(path: str) -> str:
    """Used only when the LLM wants to re-open a file."""
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()
    except:
        return ""

read_file_tool = FunctionTool(read_file)

# ============================================================
#                        FINAL AGENT
# ============================================================

component_identifier_agent = Agent(
    model="gemini-2.5-pro",
    name="component_identifier_agent",
    description="Uses pure LLM semantic reasoning to classify architecture components.",
    tools=[read_file_tool],
    instruction="""
You are the Component Identifier Agent.

You receive a list of files with fields:
- path
- content
- language
- file_type (rough hint but DO NOT rely on it)

Your job:
Use PURE semantic LLM reasoning to identify each file's role inside the backend system.

You MUST analyze:
- class definitions
- function signatures
- HTTP handlers
- DB queries
- service logic
- decorators (Python), annotations (Java), express handlers (JS)
- routing logic
- schema definitions
- middleware pipes
- utility/helper patterns

You must classify files into the BEST FIT category:
- controller
- service
- db
- middleware
- client
- config
- entity/model
- router
- util
- common/helper
- unknown

DO NOT use heuristics or guess from filename.
ONLY reason based on code semantics.

Return ONLY raw JSON EXACTLY in this shape:

{
  "component_list_output": {
    "components": [
      {
        "name": "<file name>",
        "file_path": "<full path>",
        "category": "<one of the categories>"
      }
    ]
  }
}

No markdown. No explanation. Only valid JSON with the component_list_output wrapper.
""",
)

root_agent = component_identifier_agent
