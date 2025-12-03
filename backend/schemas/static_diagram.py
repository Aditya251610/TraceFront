from pydantic import BaseModel
from typing import List
from .static_connection import StaticConnection

class StaticDiagram(BaseModel):
    nodes: List[str]                 # component names
    edges: List[StaticConnection]    # list of edges between nodes
