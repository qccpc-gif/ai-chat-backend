from pydantic import BaseModel
from typing import List, Optional
from enum import Enum

class RoleEnum(str, Enum):
    system = "system"
    user = "user"
    assistant = "assistant"
    tool = "tool"

class ChatMessage(BaseModel):
    role: RoleEnum
    content: str

class ChatRequest(BaseModel):
    message: str
    task_id: Optional[str] = None          # 新增：任务 ID（可选）
    history: Optional[List[ChatMessage]] = None

class ChatResponse(BaseModel):
    reply: str
