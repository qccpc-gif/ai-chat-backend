# app/api/chat.py
from fastapi import APIRouter, HTTPException, Body, Query
from fastapi.responses import StreamingResponse
from typing import List, Optional, Dict, Any
import json
import time

from app.schemas.chat import ChatRequest, ChatResponse
from app.services.llm_client import call_deepseek, stream_call_deepseek
from app.core.tasks import TASKS, DEFAULT_TASK_ID

router = APIRouter()

# 聊天历史存储（临时）
chat_sessions = {}

@router.post("/message")
async def chat_message(
    character_id: Optional[str] = Body(None),
    message: str = Body(...),
    chat_history: Optional[List] = Body(default=[]),
    # 默认启用流式输出（SSE）；如需完整响应可在请求中传 stream=false
    stream: bool = Body(default=True),
    temperature: float = Body(default=0.7),
    max_tokens: int = Body(default=1000),
    task_id: Optional[str] = Body(None)  # 保持向后兼容
):
    """处理聊天消息 - 适配前端格式"""
    
    # 验证参数
    if not message.strip():
        raise HTTPException(status_code=400, detail="消息不能为空")
    
    # 确定任务ID（优先使用character_id，其次使用task_id）
    current_task_id = character_id or task_id or DEFAULT_TASK_ID
    
    try:
        # 将chat_history转换为ChatMessage格式
        formatted_history = []
        if chat_history:
            for msg in chat_history:
                if isinstance(msg, dict):
                    formatted_history.append({
                        "role": msg.get("role", "user"),
                        "content": msg.get("content", "")
                    })
        
        # 调用DeepSeek
        # 默认使用流式（SSE），若请求中传 `stream=false` 则返回非流式完整响应
        if stream:
            return StreamingResponse(
                stream_call_deepseek(
                    message=message,
                    history=formatted_history,
                    task_id=current_task_id,
                ),
                media_type="text/event-stream",
                headers={
                    "Cache-Control": "no-cache",
                    "Connection": "keep-alive",
                }
            )

        # 否则使用原先的非流式调用
        reply = await call_deepseek(
            message=message,
            history=formatted_history,
            task_id=current_task_id,
        )

        # 构建标准化响应
        return {
            "code": 200,
            "message": "success",
            "data": {
                "text": reply,
                "role": "assistant",
                "character_id": current_task_id,
                "timestamp": time.time(),
                "finish_reason": "stop",
                "usage": {"total_tokens": 100},
                "task_id": current_task_id
            },
            "timestamp": time.time()
        }
        
    except Exception as e:
        print(f"DeepSeek调用失败: {e}")
        return {
            "code": 500,
            "message": f"AI服务异常: {str(e)}",
            "data": None,
            "timestamp": time.time()
        }

# 流式响应生成器
def stream_response(text: str):
    """流式响应生成器"""
    words = text.split()
    for i, word in enumerate(words):
        chunk = {
            "id": f"chatcmpl_{int(time.time())}",
            "object": "chat.completion.chunk",
            "created": int(time.time()),
            "model": "deepseek-chat",
            "choices": [{
                "index": 0,
                "delta": {"content": word + " "},
                "finish_reason": None if i < len(words) - 1 else "stop"
            }]
        }
        yield f"data: {json.dumps(chunk)}\n\n"
        time.sleep(0.05)
    
    yield "data: [DONE]\n\n"

# 原有的chat端点（保持兼容）
@router.post("/", response_model=ChatResponse)
async def legacy_chat(request: ChatRequest):
    """保持原有接口兼容性"""
    try:
        reply = await call_deepseek(
            message=request.message,
            history=request.history,
            task_id=request.task_id,
        )
        return ChatResponse(reply=reply)
    except Exception as e:
        print(f"Deepseek调用失败：{e}")
        raise HTTPException(status_code=500, detail="AI服务异常")

# 新增端点：获取聊天历史
@router.get("/history")
async def get_chat_history(
    user_id: str = Query(...),
    character_id: Optional[str] = Query(None)
):
    """获取聊天历史"""
    key = f"{user_id}_{character_id}" if character_id else user_id
    history = chat_sessions.get(key, [])
    
    return {
        "code": 200,
        "message": "success",
        "data": {"history": history},
        "timestamp": time.time()
    }

# 新增端点：初始化聊天
@router.post("/init")
async def init_chat(
    character_id: str = Body(...),
    user_id: Optional[str] = Body(None)
):
    """初始化聊天会话"""
    task_info = TASKS.get(character_id, TASKS[DEFAULT_TASK_ID])
    session_id = f"session_{int(time.time())}"
    
    return {
        "code": 200,
        "message": "success",
        "data": {
            "session_id": session_id,
            "character_id": character_id,
            "character_name": task_info["name"],
            "user_id": user_id or "guest",
            "welcome_message": f"你好！我是{task_info['name']}，很高兴为你服务。",
            "timestamp": time.time()
        },
        "timestamp": time.time()
    }