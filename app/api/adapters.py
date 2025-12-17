# app/api/adapters.py
import time
from fastapi.responses import JSONResponse

def standard_response(data=None, code=200, message="success"):
    """标准化响应格式，匹配前端期望的格式"""
    return {
        "code": code,
        "message": message,
        "data": data,
        "timestamp": time.time()
    }

def error_response(message="error", code=400, data=None):
    """错误响应格式"""
    return JSONResponse(
        status_code=code,
        content=standard_response(data, code, message)
    )