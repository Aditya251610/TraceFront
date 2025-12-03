from pydantic import BaseModel

class StaticConnection(BaseModel):
    from_component: str
    to_component: str
    reason: str   # import, injection, function call, middleware chain
