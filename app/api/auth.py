# app/api/auth.py
from fastapi import APIRouter, HTTPException, Body
import time
import secrets

router = APIRouter()

# 模拟用户数据
users_db = {
    "test": {"password": "123456", "name": "测试用户"}
}

# Token存储
tokens = {}

@router.post("/login")
async def login(
    username: str = Body(...),
    password: str = Body(...)
):
    """用户登录"""
    user = users_db.get(username)
    if not user or user["password"] != password:
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    
    # 生成token
    token = secrets.token_hex(16)
    refresh_token = secrets.token_hex(32)
    
    tokens[token] = {
        "username": username,
        "expires": time.time() + 3600,  # 1小时过期
        "refresh_token": refresh_token
    }
    
    return {
        "code": 200,
        "message": "登录成功",
        "data": {
            "token": token,
            "refresh_token": refresh_token,
            "user": {"username": username, "name": user["name"]}
        },
        "timestamp": time.time()
    }

@router.post("/refresh")
async def refresh_token(refresh_token: str = Body(...)):
    """刷新token"""
    # 查找匹配的token
    for token, data in tokens.items():
        if data.get("refresh_token") == refresh_token:
            # 生成新token
            new_token = secrets.token_hex(16)
            new_refresh_token = secrets.token_hex(32)
            
            # 更新存储
            data["token"] = new_token
            data["refresh_token"] = new_refresh_token
            data["expires"] = time.time() + 3600
            
            return {
                "code": 200,
                "message": "success",
                "data": {
                    "token": new_token,
                    "refresh_token": new_refresh_token
                },
                "timestamp": time.time()
            }
    
    raise HTTPException(status_code=401, detail="刷新token无效")