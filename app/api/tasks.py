# app/api/tasks.py
from fastapi import APIRouter, HTTPException
from typing import List, Optional
import time

from app.core.tasks import TASKS, DEFAULT_TASK_ID
from app.schemas.task import TaskItem
from app.api.adapters import standard_response, error_response

router = APIRouter()

# 扩展TaskItem模型
class ExtendedTaskItem(TaskItem):
    enabled: bool = True
    config: Optional[dict] = {}
    system_prompt: Optional[str] = ""

@router.get("/", response_model=List[TaskItem])
async def list_tasks():
    """获取任务列表 - 保持原有功能"""
    items = []
    for task_id, info in TASKS.items():
        items.append(TaskItem(
            id=task_id,
            name=info["name"],
            description=info["description"],
        ))
    
    # 包装为前端期望的格式
    return {
        "code": 200,
        "message": "success",
        "data": {"tasks": items, "total": len(items)},
        "timestamp": time.time()
    }

@router.get("/detail")
async def get_task_detail(task_id: Optional[str] = None):
    """获取任务详情 - 支持前端character配置"""
    if not task_id:
        task_id = DEFAULT_TASK_ID
    
    task_info = TASKS.get(task_id)
    if not task_info:
        raise HTTPException(status_code=404, detail="任务不存在")
    
    return standard_response({
        "id": task_id,
        "name": task_info["name"],
        "description": task_info["description"],
        "system_prompt": task_info.get("system_prompt", ""),
        "enabled": True,
        "config": {
            "temperature": 0.7,
            "max_tokens": 1000,
            "model": "deepseek-chat"
        }
    })

@router.get("/all")
async def get_all_tasks():
    """获取所有任务详情"""
    tasks = []
    colors = ["#5CDBD3", "#FF7875", "#FFC069", "#69c0ff", "#95de64", "#ff85c0", "#b37feb"]
    
    # 定义分类 ID 列表
    cyberpunk_ids = ["david", "lucy", "rebecca"]
    saekano_ids = ["megumi", "eriri", "utaha"] # 新增路人女主组

    for index, (task_id, info) in enumerate(TASKS.items()):
        # 1. 默认值
        series = "魔国联邦"
        anime = "关于我转生成为史莱姆这档事"
        
        # 2. 判断是否属于赛博朋克
        if task_id in cyberpunk_ids:
            series = "赛博朋克学院"
            anime = "赛博朋克的边缘行者"
            
        # 3. 判断是否属于路人女主 (新增逻辑)
        elif task_id in saekano_ids:
            series = "日常系恋爱"
            anime = "路人女主的养成方法"
            
        color_index = index % len(colors)
            
        tasks.append({
            "id": task_id,
            "name": info["name"],
            "description": info["description"],
            "series": series,      
            "anime_name": anime,   
            "system_prompt": info.get("system_prompt", ""),
            "personality": info.get("description", "").split("。")[0],
            "speaking_style": "角色特有",
            "ai_model": "deepseek",
            "avatar_color": colors[color_index] 
        })
    
    return standard_response({"characters": tasks})