from pydantic import BaseModel

class TaskItem(BaseModel):
    id: str
    name: str
    description: str
