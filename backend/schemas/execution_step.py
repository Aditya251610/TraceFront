from pydantic import BaseModel
from typing import Optional, Literal

class ExecutionStep(BaseModel):
    id: str
    component: str
    description: str
    status: Literal["ok", "error"]
    timestamp: Optional[float] = None
    message: Optional[str] = None
