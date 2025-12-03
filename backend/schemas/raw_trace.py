from pydantic import BaseModel

class RawTrace(BaseModel):
    trace: str
