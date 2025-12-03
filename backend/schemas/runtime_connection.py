from pydantic import BaseModel
from typing import Optional

class RuntimeConnection(BaseModel):
    from_component: str
    to_component: str
    protocol: str                # http, db, grpc, internal
    detail: Optional[str] = None # URL, SQL query, payload, etc.
