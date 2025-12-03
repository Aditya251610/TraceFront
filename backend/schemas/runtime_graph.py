from pydantic import BaseModel
from typing import List
from .runtime_connection import RuntimeConnection

class RuntimeGraph(BaseModel):
    connections: List[RuntimeConnection]
