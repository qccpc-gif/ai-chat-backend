# main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import time

# 导入所有路由
from app.api.chat import router as chat_router
from app.api.tasks import router as tasks_router
from app.api.auth import router as auth_router  # 新增这行

app = FastAPI(title="AI Chat Backend", version="1.0.0")

# CORS配置 - 允许HBuilderX访问
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # HBuilderX开发服务器端口
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID"]
)

# 中间件：添加请求ID（与前端api.js配合）
@app.middleware("http")
async def add_request_id(request, call_next):
    request_id = request.headers.get("X-Request-ID", f"req_{int(time.time())}")
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response

# ==================== 这里就是 app.include_router 的位置 ====================
# 包含路由（注意前缀调整，匹配前端backend.js）
app.include_router(chat_router, prefix="/api/chat", tags=["chat"])
app.include_router(tasks_router, prefix="/api/tasks", tags=["tasks"])
app.include_router(auth_router, prefix="/api/auth", tags=["auth"])  # 在这里添加这一行
# ==========================================================================

# 健康检查端点（匹配backend.js的monitor.health）
@app.get("/api/health")
async def health_check():
    return {
        "status": "healthy", 
        "service": "ai-chat-backend",
        "timestamp": time.time()
    }

# 测试端点（保持原有功能）
@app.get("/api/ping")
async def ping():
    return {"message": "pong"}

# 新增：WebSocket端点（可选，如果需要）
from fastapi import WebSocket
@app.websocket("/ws/chat/{user_id}")
async def websocket_endpoint(websocket: WebSocket, user_id: str):
    await websocket.accept()
    try:
        while True:
            data = await websocket.receive_text()
            # 处理WebSocket消息
            await websocket.send_text(f"Message received: {data}")
    except Exception as e:
        print(f"WebSocket error: {e}")