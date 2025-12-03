from pydantic import BaseModel
from typing import List, Optional

from .component import Component
from .static_diagram import StaticDiagram
from .execution_path import ExecutionPath
from .runtime_graph import RuntimeGraph

class TraceReport(BaseModel):
    components: List[Component]
    static_diagram: StaticDiagram
    execution_path: ExecutionPath
    runtime_graph: RuntimeGraph
    root_cause: Optional[str] = None
    fix_suggestion: Optional[str] = None
