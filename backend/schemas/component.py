from pydantic import BaseModel
from typing import Optional

class Component(BaseModel):
    name: str
    description: Optional[str] = None
    category: str                # controller, service, db, middleware
    file_path: str
