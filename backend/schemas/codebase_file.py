from pydantic import BaseModel
from typing import Optional

class CodebaseFile(BaseModel):
    path: str
    content: str
    language: Optional[str] = None       # ts, js, py, go, etc.
    file_type: Optional[str] = "unknown" # controller, service, middleware, db, unknown

