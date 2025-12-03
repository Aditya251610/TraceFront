from pydantic import BaseModel
from typing import Literal

class RootCauseReport(BaseModel):
    root_cause: str
    fix_suggestion: str
    severity: Literal["low", "medium", "high"] = "medium"
