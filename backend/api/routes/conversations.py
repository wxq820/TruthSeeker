"""
对话与消息管理 API 路由
处理对话创建、消息发送、历史加载等操作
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

class ConversationCreate(BaseModel):
    title: str
    preview: Optional[str] = ''


class MessageCreate(BaseModel):
    conversation_id: str
    role: str  # user / model
    content: str
    sender: Optional[str] = None
    model_name: Optional[str] = None
    vendor: Optional[str] = None
    role_type: Optional[str] = None
    tokens_used: Optional[int] = 0


class ConversationUpdate(BaseModel):
    title: Optional[str] = None
    preview: Optional[str] = None
    is_pinned: Optional[bool] = None


class ConversationResponse(BaseModel):
    id: str
    title: str
    preview: str
    is_pinned: bool = False
    created_at: str
    updated_at: str


class AutoTitleResponse(BaseModel):
    updated: bool
    title: str


class MessageResponse(BaseModel):
    id: str
    conversation_id: str
    role: str
    content: str
    sender: Optional[str] = None
    model_name: Optional[str] = None
    vendor: Optional[str] = None
    role_type: Optional[str] = None
    tokens_used: int = 0
    created_at: str


# ============== 对话 CRUD ==============

@router.post("", response_model=ConversationResponse)
async def create_conversation(data: ConversationCreate):
    """创建新对话"""
    db = get_db()
    conv_id = str(uuid.uuid4())[:12]
    db.create_conversation(conv_id, data.title, data.preview or '')
    conv = db.get_conversation(conv_id)
    if not conv:
        raise HTTPException(status_code=500, detail="Failed to create conversation")
    return ConversationResponse(**conv)


@router.get("", response_model=List[ConversationResponse])
async def list_conversations():
    """获取所有对话列表"""
    db = get_db()
    conversations = db.get_all_conversations()
    return [ConversationResponse(**c) for c in conversations]


# ============== 消息操作 - 必须放在 /{conv_id} 之前！ ==============

@router.post("/messages", response_model=MessageResponse)
async def send_message(data: MessageCreate):
    """发送消息到指定对话"""
    db = get_db()
    conv = db.get_conversation(data.conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    msg_id = str(uuid.uuid4())
    from datetime import datetime
    created_at = datetime.now().isoformat()
    db.save_message(
        msg_id=msg_id,
        conv_id=data.conversation_id,
        role=data.role,
        content=data.content,
        sender=data.sender,
        model_name=data.model_name,
        vendor=data.vendor,
        role_type=data.role_type,
        tokens_used=data.tokens_used or 0
    )

    return MessageResponse(
        id=msg_id,
        conversation_id=data.conversation_id,
        role=data.role,
        content=data.content,
        sender=data.sender,
        model_name=data.model_name,
        vendor=data.vendor,
        role_type=data.role_type,
        tokens_used=data.tokens_used or 0,
        created_at=created_at
    )


@router.put("/messages/{msg_id}", response_model=MessageResponse)
async def update_message(msg_id: str, content: str):
    """更新消息内容（用于流式完成后更新完整内容）"""
    db = get_db()
    db.update_message(msg_id, content)
    with db.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM messages WHERE id = ?", (msg_id,))
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Message not found")
        return MessageResponse(**dict(row))


# ============== 对话资源 - /{conv_id} 必须放在 /messages 之后！ ==============

@router.get("/{conv_id}", response_model=ConversationResponse)
async def get_conversation(conv_id: str):
    """获取单个对话"""
    db = get_db()
    conv = db.get_conversation(conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return ConversationResponse(**conv)


@router.post("/{conv_id}/auto-title", response_model=AutoTitleResponse)
async def auto_title_conversation(conv_id: str):
    """用第一个启用模型根据首条用户消息生成对话标题（失败静默保留原标题）"""
    db = get_db()
    conv = db.get_conversation(conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    messages = db.get_conversation_messages(conv_id)
    first_user = next((m for m in messages if m.get("role") == "user"), None)
    if not first_user:
        return AutoTitleResponse(updated=False, title=conv["title"])

    # 选排序最靠前的启用模型
    from api.routes.models import models_storage
    enabled = sorted(
        (m for m in models_storage.values() if m.get("enable")),
        key=lambda m: m.get("sort_index") or 0,
    )
    if not enabled:
        return AutoTitleResponse(updated=False, title=conv["title"])

    model = {
        "id": enabled[0]["id"],
        "vendor": enabled[0].get("vendor", ""),
        "model_name": enabled[0].get("model_name", ""),
        "api_key": enabled[0].get("api_key", ""),
        "base_url": enabled[0].get("base_url", ""),
    }

    from api.routes.tasks import _call_model
    text = first_user["content"][:500]
    raw = await _call_model(model, [{
        "role": "user",
        "content": f"为下面的用户问题生成一个不超过16个字的简短标题。直接输出标题本身，不要引号、句号或任何解释。\n\n{text}",
    }])

    title = raw.strip().strip('"“”「」').replace("\n", " ")
    if not title or title.startswith("[错误]") or title.startswith("[调用失败]"):
        return AutoTitleResponse(updated=False, title=conv["title"])

    title = title[:30]
    db.update_conversation(conv_id, title=title)
    return AutoTitleResponse(updated=True, title=title)


@router.put("/{conv_id}", response_model=ConversationResponse)
async def update_conversation(conv_id: str, data: ConversationUpdate):
    """更新对话标题/预览/置顶状态"""
    db = get_db()
    db.update_conversation(
        conv_id,
        title=data.title,
        preview=data.preview,
        is_pinned=data.is_pinned
    )
    conv = db.get_conversation(conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return ConversationResponse(**conv)


@router.delete("/{conv_id}")
async def delete_conversation(conv_id: str):
    """删除对话及其所有消息"""
    db = get_db()
    conv = db.get_conversation(conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    db.delete_conversation(conv_id)
    return {"success": True, "message": "Conversation deleted"}


@router.get("/{conv_id}/messages", response_model=List[MessageResponse])
async def get_messages(conv_id: str):
    """获取对话的所有消息"""
    db = get_db()
    conv = db.get_conversation(conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    messages = db.get_conversation_messages(conv_id)
    return [MessageResponse(**m) for m in messages]
