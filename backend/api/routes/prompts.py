"""
Prompt 模板管理 API 路由
处理 Prompt 模板的 CRUD 操作
"""

import os

# 添加项目根目录到路径
import sys
import uuid
from typing import List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

_project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from db.database import get_db

router = APIRouter()


# ============== Pydantic Models ==============

class PromptCreate(BaseModel):
    role: str
    name: str
    description: Optional[str] = ''
    prompt_template: str


class PromptUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    prompt_template: Optional[str] = None


class PromptResponse(BaseModel):
    id: str
    role: str
    name: str
    description: Optional[str]
    prompt_template: str
    created_at: str
    updated_at: str


# ============== API 端点 ==============

@router.get("", response_model=List[PromptResponse])
async def list_prompts():
    """获取所有 Prompt 模板"""
    db = get_db()
    # 初始化默认模板（如果不存在）
    db.init_default_prompts()
    prompts = db.get_all_prompts()
    return [PromptResponse(**p) for p in prompts]


@router.get("/{prompt_id}", response_model=PromptResponse)
async def get_prompt(prompt_id: str):
    """获取单个 Prompt 模板"""
    db = get_db()
    prompt = db.get_prompt(prompt_id)
    if not prompt:
        raise HTTPException(status_code=404, detail="Prompt not found")
    return PromptResponse(**prompt)


@router.post("", response_model=PromptResponse)
async def create_prompt(data: PromptCreate):
    """创建 Prompt 模板"""
    db = get_db()
    prompt_id = data.role or str(uuid.uuid4())[:8]
    db.save_prompt(prompt_id, data.role, data.name, data.description or '', data.prompt_template)
    prompt = db.get_prompt(prompt_id)
    return PromptResponse(**prompt)


@router.put("/{prompt_id}", response_model=PromptResponse)
async def update_prompt(prompt_id: str, data: PromptUpdate):
    """更新 Prompt 模板"""
    db = get_db()
    prompt = db.get_prompt(prompt_id)
    if not prompt:
        raise HTTPException(status_code=404, detail="Prompt not found")

    db.save_prompt(
        prompt_id,
        prompt["role"],
        data.name or prompt["name"],
        data.description if data.description is not None else prompt["description"],
        data.prompt_template or prompt["prompt_template"]
    )
    prompt = db.get_prompt(prompt_id)
    return PromptResponse(**prompt)


@router.delete("/{prompt_id}")
async def delete_prompt(prompt_id: str):
    """删除 Prompt 模板"""
    db = get_db()
    prompt = db.get_prompt(prompt_id)
    if not prompt:
        raise HTTPException(status_code=404, detail="Prompt not found")
    db.delete_prompt(prompt_id)
    return {"success": True, "message": "Prompt deleted"}
