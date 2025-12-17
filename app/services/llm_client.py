import httpx
from typing import List, Optional, Any, AsyncGenerator
from app.core.config import settings
from app.core.tasks import TASKS, DEFAULT_TASK_ID
import json
import time

async def call_deepseek(
    message: str,
    history: Optional[List[Any]] = None,
    task_id: Optional[str] = None,
) -> str:
    """
    调用 DeepSeek API (修复版)
    """
    # 1. 获取任务 ID
    if not task_id:
        task_id = DEFAULT_TASK_ID

    # 2. 获取 System Prompt
    task_info = TASKS.get(task_id, TASKS.get(DEFAULT_TASK_ID))
    if not task_info:
        system_prompt = "You are a helpful assistant."
    else:
        system_prompt = task_info.get("system_prompt", "You are a helpful assistant.")

    # 3. 初始化消息列表
    messages = [
        {"role": "system", "content": system_prompt}
    ]

    # 4. 处理历史消息
    if history:
        for m in history:
            role = "user"
            content = ""
            if isinstance(m, dict):
                role = m.get("role", "user")
                content = m.get("content", "")
            elif hasattr(m, "role"):
                role = m.role
                content = m.content
            messages.append({"role": role, "content": content})

    # 5. 添加当前用户消息
    messages.append({"role": "user", "content": message})

    # 6. 检查 API Key
    if not settings.DEEPSEEK_API_KEY:
        print("Error: DEEPSEEK_API_KEY is missing.")
        return "错误：后端未配置 API Key"

    # 7. 准备请求
    headers = {
        "Authorization": f"Bearer {settings.DEEPSEEK_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": settings.DEEPSEEK_MODEL or "deepseek-chat",
        "messages": messages,
        "stream": False,
        "max_tokens": 1024,
        "temperature": 0.7,
    }

    # 8. 发起请求
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                f"{settings.DEEPSEEK_BASE_URL}/chat/completions",
                headers=headers,
                json=payload,
            )
        
        if resp.status_code != 200:
            return f"AI服务出错 (HTTP {resp.status_code})"

        data = resp.json()
        if "choices" in data and len(data["choices"]) > 0:
            return data["choices"][0]["message"]["content"]
        
        return "AI 没有返回任何内容"

    except Exception as e:
        print(f"请求异常: {str(e)}")
        return f"连接失败: {str(e)}"


async def stream_call_deepseek(
    message: str,
    history: Optional[List[Any]] = None,
    task_id: Optional[str] = None,
) -> AsyncGenerator[str, None]:
    """
    将来自 DeepSeek 的流式响应原样转为 SSE chunk（每次 yield 一个包含 data: ... 的字符串）
    支持服务端以 SSE 或 chunked JSON 行返回的常见格式。
    """
    if not task_id:
        task_id = DEFAULT_TASK_ID

    task_info = TASKS.get(task_id, TASKS.get(DEFAULT_TASK_ID))
    system_prompt = task_info.get("system_prompt", "You are a helpful assistant.") if task_info else "You are a helpful assistant."

    messages = [
        {"role": "system", "content": system_prompt}
    ]

    if history:
        for m in history:
            role = "user"
            content = ""
            if isinstance(m, dict):
                role = m.get("role", "user")
                content = m.get("content", "")
            elif hasattr(m, "role"):
                role = m.role
                content = m.content
            messages.append({"role": role, "content": content})

    messages.append({"role": "user", "content": message})

    if not settings.DEEPSEEK_API_KEY:
        yield f"data: {json.dumps({'error': 'DEEPSEEK_API_KEY missing'})}\n\n"
        return

    headers = {
        "Authorization": f"Bearer {settings.DEEPSEEK_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": settings.DEEPSEEK_MODEL or "deepseek-chat",
        "messages": messages,
        "stream": True,
        "max_tokens": 1024,
        "temperature": 0.7,
    }

    try:
        async with httpx.AsyncClient(timeout=None) as client:
            async with client.stream(
                "POST",
                f"{settings.DEEPSEEK_BASE_URL}/chat/completions",
                headers=headers,
                json=payload,
            ) as resp:
                if resp.status_code != 200:
                    yield f"data: {json.dumps({'error': f'HTTP {resp.status_code}'})}\n\n"
                    return

                async for line in resp.aiter_lines():
                    if not line:
                        continue
                    text = line.strip()
                    # 支持服务端直接返回 SSE 行（以 data: 开头）
                    if text.startswith("data:"):
                        payload_text = text[5:].strip()
                        if payload_text == "[DONE]":
                            yield "data: [DONE]\n\n"
                            return
                        try:
                            obj = json.loads(payload_text)
                        except Exception:
                            # 非 JSON 内容，直接转发
                            yield f"data: {json.dumps({'raw': payload_text})}\n\n"
                            continue

                        # 尝试提取增量内容
                        content = None
                        try:
                            choices = obj.get("choices")
                            if choices and len(choices) > 0:
                                ch = choices[0]
                                if isinstance(ch, dict):
                                    if 'delta' in ch and isinstance(ch['delta'], dict):
                                        content = ch['delta'].get('content')
                                    elif 'message' in ch and isinstance(ch['message'], dict):
                                        content = ch['message'].get('content')
                                    else:
                                        content = ch.get('text') or ch.get('content')
                        except Exception:
                            content = None

                        if content:
                            chunk = {
                                "id": f"chatcmpl_{int(time.time())}",
                                "object": "chat.completion.chunk",
                                "created": int(time.time()),
                                "model": settings.DEEPSEEK_MODEL,
                                "choices": [{
                                    "index": 0,
                                    "delta": {"content": content},
                                    "finish_reason": None
                                }]
                            }
                            yield f"data: {json.dumps(chunk)}\n\n"
                    else:
                        # 如果不是以 data: 开头，尝试解析为 JSON 行并处理
                        try:
                            obj = json.loads(text)
                            # 同样尝试提取内容
                            content = None
                            choices = obj.get("choices") if isinstance(obj, dict) else None
                            if choices and len(choices) > 0:
                                ch = choices[0]
                                if isinstance(ch, dict):
                                    if 'delta' in ch and isinstance(ch['delta'], dict):
                                        content = ch['delta'].get('content')
                                    elif 'message' in ch and isinstance(ch['message'], dict):
                                        content = ch['message'].get('content')
                                    else:
                                        content = ch.get('text') or ch.get('content')
                            if content:
                                chunk = {
                                    "id": f"chatcmpl_{int(time.time())}",
                                    "object": "chat.completion.chunk",
                                    "created": int(time.time()),
                                    "model": settings.DEEPSEEK_MODEL,
                                    "choices": [{
                                        "index": 0,
                                        "delta": {"content": content},
                                        "finish_reason": None
                                    }]
                                }
                                yield f"data: {json.dumps(chunk)}\n\n"
                        except Exception:
                            yield f"data: {json.dumps({'raw': text})}\n\n"

        # 结束标记
        yield "data: [DONE]\n\n"

    except Exception as e:
        yield f"data: {json.dumps({'error': str(e)})}\n\n"