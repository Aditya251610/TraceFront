from pydantic import BaseModel
from typing import List
from .execution_step import ExecutionStep

class ExecutionPath(BaseModel):
    steps: List[ExecutionStep]
