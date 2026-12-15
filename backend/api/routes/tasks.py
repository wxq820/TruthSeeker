"""
任务管理 API 路由
处理辩论任务的创建、查询、启动、干预等操作
"""

import asyncio
import json
import logging
import uuid
from datetime import datetime
from typing import List, Optional

# 后台辩论流程依赖
from api.routes.debate_defaults import MAX_TOKENS, TEMPERATURE
from api.routes.models import _storage as models_storage_crypto
from api.routes.models import models_storage

# 从 stream_helper 导入 manager 设置函数
from api.routes.stream_helper import _stream_model, get_last_tool_calls, set_manager
from core.agent_loop import (
    ModelReply,
    PermissionRequest,
    agent_loop,
)
from core.config import settings
from core.crypto_storage import resolve_api_key
from core.prompt_engine import get_prompt_engine
from core.tokens import Usage, resolve_usage
from db.database import get_db
from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from rag.citation import parse_citations, parse_conflicts, parse_uncertain
from utils.state_enum import InterventionAction, InterventionRecord, ModelStatus, RoleType
from utils.state_enum import ModelResponse as ModelResponseRecord
from utils.state_enum import TaskStatus as DBTaskStatus

logger = logging.getLogger("truthseeker.tasks")

router = APIRouter()

# 最近一次 _call_model 的 token 用量（供调用方写入 tasks/DB；A6）
_last_call_usage: Usage = Usage()

# 最近一次 Agent 循环结果（C3，供工具调用记录落库）
_last_agent_result = None

# C6: 循环内工具权限等待通道：task_id -> request_id -> {"event": Event, "approved": bool|None}
_permission_waiters: dict[str, dict[str, dict]] = {}
PERMISSION_TIMEOUT_SECONDS = 120


class ToolPermissionDecision(BaseModel):
    """C6: 工具权限确认请求体。"""

    request_id: str
    approved: bool


def get_last_call_usage() -> Usage:
    """返回最近一次模型调用（_call_model 或 _stream_model）解析出的 token 用量。"""
    return _last_call_usage


def set_last_call_usage(usage: Usage) -> None:
    """流式调用结束后写回用量，供辩论调度落库。"""
    global _last_call_usage
    _last_call_usage = usage


# ============== Pydantic Models ==============

class TaskCreate(BaseModel):
    """创建任务请求"""
    requirement: str
    title: Optional[str] = None
    target_rounds: int = 3
    model_ids: Optional[List[str]] = None


class TaskInterrupt(BaseModel):
    """用户干预请求"""
    action: str  # CONTINUE, MODIFY, STOP
    content: Optional[str] = None  # MODIFY 时必填


class TaskStatus(BaseModel):
    """任务状态响应"""
    task_id: str
    state: str
    current_round: int
    current_model_index: int
    target_rounds: int
    total_models: int
    progress_percent: float
    current_model_name: Optional[str] = None
    current_role: Optional[str] = None
    total_tokens: int = 0


class ModelResponse(BaseModel):
    """模型响应"""
    id: str
    vendor: str
    model_name: str
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    enable: bool = True
    sort_index: int = 0


# ============== WebSocket 连接管理 ==============

class ConnectionManager:
    """WebSocket 连接管理器"""

    def __init__(self):
        self.active_connections: dict[str, WebSocket] = {}

    async def connect(self, task_id: str, websocket: WebSocket):
        await websocket.accept()
        self.active_connections[task_id] = websocket

    def disconnect(self, task_id: str):
        if task_id in self.active_connections:
            del self.active_connections[task_id]

    async def send_message(self, task_id: str, message: dict):
        if task_id in self.active_connections:
            await self.active_connections[task_id].send_json(message)

    async def broadcast(self, message: dict):
        for connection in self.active_connections.values():
            await connection.send_json(message)


manager = ConnectionManager()
set_manager(manager)


# ============== C6: 工具权限确认通道 ==============

def make_permission_callback(task_id: str):
    """构造循环内权限确认回调：发 WebSocket 请求 → asyncio.Event 等待 → 返回结果。"""

    async def callback(req: PermissionRequest) -> bool:
        waiters = _permission_waiters.setdefault(task_id, {})
        waiter = {"event": asyncio.Event(), "approved": None}
        waiters[req.request_id] = waiter

        await manager.send_message(
            task_id,
            {
                "type": "tool_permission_request",
                "task_id": task_id,
                **req.to_dict(),
            },
        )
        try:
            await asyncio.wait_for(waiter["event"].wait(), timeout=PERMISSION_TIMEOUT_SECONDS)
        except asyncio.TimeoutError:
            logger.warning("Tool permission timed out: task=%s request=%s", task_id, req.request_id)
            return False  # 超时默认拒绝（安全默认）
        finally:
            waiters.pop(req.request_id, None)
        return bool(waiter["approved"])

    return callback


async def notify_agent_state(task_id: str, state: str, payload: dict) -> None:
    """C6: 通知前端 agent 循环进入等待权限/恢复生成状态。"""
    task = tasks_storage.get(task_id)
    if task is not None:
        task["state"] = state
    await manager.send_message(
        task_id,
        {"type": "state_change", "new_state": state, "task_id": task_id, **payload},
    )


def make_state_callback(task_id: str):
    async def callback(state: str, payload: dict) -> None:
        await notify_agent_state(task_id, state, payload)

    return callback


# ============== 任务状态存储 ==============

# 内存中的运行时状态（辩论进行中的轮次/干预信号），持久化在 SQLite
tasks_storage: dict[str, dict] = {}

# role 英文标识 → 中文显示名（数据库 model_responses.role 存的是英文标识）
ROLE_DISPLAY = {
    RoleType.INITIATOR.value: "立论者",
    RoleType.EVOLVER.value: "辩驳者",
    RoleType.VALIDATOR.value: "终审者",
    RoleType.COMPRESSOR.value: "压缩器",
}


def _db_persist(label: str, fn, *args, **kwargs):
    """持久化辅助：DB 写入失败只记日志，不中断辩论流程"""
    try:
        if not fn(*args, **kwargs):
            logger.warning(f"[DB] {label} 返回失败")
    except Exception as e:
        logger.error(f"[DB] {label} 异常: {e}")


# ============== API 端点 ==============

@router.post("", response_model=dict)
async def create_task(task: TaskCreate):
    """创建新的辩论任务"""
    task_id = str(uuid.uuid4())[:8]
    title = task.title or task.requirement[:30] + "..."

    # 创建任务记录
    task_record = {
        "task_id": task_id,
        "title": title,
        "requirement": task.requirement,
        "state": "INIT",
        "current_round": 0,
        "target_rounds": task.target_rounds,
        "model_ids": task.model_ids or [],
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat()
    }

    tasks_storage[task_id] = task_record

    # 持久化任务记录
    db = get_db()
    if db.create_task(task_id, title, task.requirement):
        _db_persist("update_task(total_rounds/models_used)", db.update_task,
                    task_id, total_rounds=task.target_rounds, models_used=len(task_record["model_ids"]))

    return {
        "success": True,
        "task_id": task_id,
        "title": title
    }


@router.get("/{task_id}", response_model=dict)
async def get_task(task_id: str):
    """获取任务详情（内存优先，重启后回退数据库）"""
    if task_id in tasks_storage:
        return tasks_storage[task_id]

    row = get_db().get_task(task_id)
    if row:
        return {
            "task_id": row["task_id"],
            "title": row["title"],
            "requirement": row["requirement"],
            "state": row["status"],
            "total_rounds": row["total_rounds"],
            "final_report": row["final_conclusion"],
            "created_at": row["created_at"],
            "completed_at": row["completed_at"],
        }
    raise HTTPException(status_code=404, detail="Task not found")


@router.get("/{task_id}/status", response_model=TaskStatus)
async def get_task_status(task_id: str):
    """获取任务状态"""
    if task_id not in tasks_storage:
        raise HTTPException(status_code=404, detail="Task not found")

    task = tasks_storage[task_id]
    state = task.get("state", "INIT")
    current_round = task.get("current_round", 0)
    target_rounds = task.get("target_rounds", 3)
    model_ids = task.get("model_ids", [])

    # 计算进度
    if state == "ALL_FINISH":
        progress = 100.0
    elif state == "INIT":
        progress = 0.0
    else:
        progress = min(95.0, (current_round / target_rounds) * 100)

    return TaskStatus(
        task_id=task_id,
        state=state,
        current_round=current_round,
        current_model_index=task.get("current_model_index", 0),
        target_rounds=target_rounds,
        total_models=len(model_ids),
        progress_percent=progress,
        current_model_name=task.get("current_model_name"),
        current_role=task.get("current_role"),
        total_tokens=task.get("total_tokens", 0),
    )


@router.get("/{task_id}/token-usage")
async def get_token_usage(task_id: str):
    """A6: 按任务查询 token 累计与成本（数据库为准）"""
    return get_db().get_task_token_usage(task_id)


@router.get("/{task_id}/trace")
async def get_task_trace(task_id: str):
    """C7: 获取任务完整 Agent 决策轨迹（可离线回放）。"""
    events = get_db().get_task_trace(task_id)
    return {"task_id": task_id, "events": events, "count": len(events)}


@router.post("/{task_id}/start")
async def start_task(task_id: str):
    """启动辩论任务"""
    if task_id not in tasks_storage:
        raise HTTPException(status_code=404, detail="Task not found")

    task = tasks_storage[task_id]
    task["state"] = "MODEL_GENERATING"
    task["updated_at"] = datetime.now().isoformat()
    _db_persist("update_task(RUNNING)", get_db().update_task, task_id, status=DBTaskStatus.RUNNING)

    # 通过 WebSocket 通知客户端
    await manager.send_message(task_id, {
        "type": "state_change",
        "old_state": "INIT",
        "new_state": "MODEL_GENERATING",
        "task_id": task_id
    })

    # 启动后台辩论流程
    asyncio.create_task(run_debate(task_id))

    return {"success": True, "message": "Task started"}


@router.post("/{task_id}/interrupt")
async def interrupt_task(task_id: str, interrupt: TaskInterrupt):
    """用户干预任务"""
    if task_id not in tasks_storage:
        raise HTTPException(status_code=404, detail="Task not found")

    task = tasks_storage[task_id]

    # 验证 action
    valid_actions = ["CONTINUE", "MODIFY", "STOP"]
    if interrupt.action not in valid_actions:
        raise HTTPException(status_code=400, detail=f"Invalid action. Must be one of {valid_actions}")

    if interrupt.action == "MODIFY" and not interrupt.content:
        raise HTTPException(status_code=400, detail="Content is required for MODIFY action")

    # 处理干预
    task["last_interrupt"] = {
        "action": interrupt.action,
        "content": interrupt.content,
        "timestamp": datetime.now().isoformat()
    }

    await manager.send_message(task_id, {
        "type": "intervention_acknowledged",
        "action": interrupt.action,
        "task_id": task_id
    })

    return {"success": True, "message": f"Action '{interrupt.action}' acknowledged"}


@router.post("/{task_id}/tool-permission")
async def decide_tool_permission(task_id: str, decision: ToolPermissionDecision):
    """C6: 用户确认/拒绝 mutating 工具，唤醒正在等待的 agent 循环。"""
    if task_id not in tasks_storage:
        raise HTTPException(status_code=404, detail="Task not found")

    waiters = _permission_waiters.get(task_id, {})
    waiter = waiters.get(decision.request_id)
    if waiter is None:
        raise HTTPException(
            status_code=404,
            detail="Permission request not found (expired, already answered, or wrong task)",
        )

    waiter["approved"] = decision.approved
    waiter["event"].set()
    await manager.send_message(task_id, {
        "type": "tool_permission_resolved",
        "request_id": decision.request_id,
        "approved": decision.approved,
        "task_id": task_id,
    })
    return {"success": True, "request_id": decision.request_id, "approved": decision.approved}


@router.get("/{task_id}/responses")
async def get_responses(task_id: str):
    """获取辩论响应历史（数据库优先，保证重启后可查）"""
    rows = get_db().get_task_responses(task_id)
    if rows:
        return [
            {
                "model_id": row["model_id"],
                "model_name": row["model_name"],
                "vendor": row["vendor"],
                "role": row["role"],
                "role_display": ROLE_DISPLAY.get(row["role"], row["role"]),
                "content": row["content"],
                "round_num": row["round_num"],
                "model_index": row["model_index"],
                "timestamp": row["created_at"],
            }
            for row in rows
        ]

    task = tasks_storage.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task.get("responses", [])


@router.get("")
async def list_tasks():
    """获取所有任务列表（数据库记录 + 运行中任务）"""
    db = get_db()
    result = {}
    for summary in db.get_all_tasks():
        result[summary.task_id] = {
            "task_id": summary.task_id,
            "title": summary.title,
            "requirement": summary.requirement_preview,
            "state": summary.status.value,
            "total_rounds": summary.total_rounds,
            "final_report": summary.final_conclusion,
            "created_at": summary.created_at.isoformat(),
            "completed_at": summary.completed_at.isoformat() if summary.completed_at else None,
        }
    # 运行中的任务以内存实时状态为准
    for task_id, task in tasks_storage.items():
        result[task_id] = {**result.get(task_id, {}), **task}
    return list(result.values())


@router.delete("/{task_id}")
async def delete_task(task_id: str):
    """删除任务"""
    tasks_storage.pop(task_id, None)
    manager.disconnect(task_id)
    _db_persist("delete_task", get_db().delete_task, task_id)

    return {"success": True, "message": "Task deleted"}


# ============== WebSocket 端点 ==============

@router.websocket("/ws/{task_id}")
async def websocket_endpoint(websocket: WebSocket, task_id: str):
    """WebSocket 连接端点"""
    await manager.connect(task_id, websocket)

    try:
        # 如果任务存在，发送当前状态
        if task_id in tasks_storage:
            await websocket.send_json({
                "type": "connected",
                "task_id": task_id,
                "state": tasks_storage[task_id].get("state", "INIT")
            })

        while True:
            # 接收客户端消息
            data = await websocket.receive_json()

            # 处理心跳
            if data.get("type") == "ping":
                await websocket.send_json({"type": "pong"})

            # 处理获取状态请求
            elif data.get("type") == "get_status" and task_id in tasks_storage:
                task = tasks_storage[task_id]
                await websocket.send_json({
                    "type": "status_update",
                    "task_id": task_id,
                    "state": task.get("state", "INIT"),
                    "current_round": task.get("current_round", 0)
                })

    except WebSocketDisconnect:
        manager.disconnect(task_id)


# ============== 后台辩论流程 ==============


async def run_debate(task_id: str):
    """后台运行辩论流程 - 真实 AI 模型调用"""
    logger.info(f"辩论开始: task_id={task_id}")

    if task_id not in tasks_storage:
        return

    task = tasks_storage[task_id]
    prompt_engine = get_prompt_engine()

    # 获取启用的模型 - 从 models API 存储
    model_ids = task.get("model_ids", [])

    if not model_ids:
        # 使用所有启用的模型
        enabled_models = [m for m in models_storage.values() if m.get("enable", False)]
    else:
        enabled_models = [models_storage[mid] for mid in model_ids if mid in models_storage and models_storage[mid].get("enable", False)]

    logger.debug(f"启用模型 {len(enabled_models)} 个: {[m.get('id') for m in enabled_models]}")

    if not enabled_models:
        await manager.send_message(task_id, {
            "type": "error",
            "error": "没有可用的模型，请先在设置中添加并启用模型",
            "task_id": task_id
        })
        return

    # 按 sort_index 排序
    enabled_models.sort(key=lambda x: x.get("sort_index", 0))

    # 构建模型队列
    model_queue = [
        {
            "id": m["id"],
            "vendor": m.get("vendor", "").lower(),
            "model_name": m.get("model_name", ""),
            "api_key": resolve_api_key(m, models_storage_crypto),
            "base_url": m.get("base_url", ""),
            "enable": True,
            "sort_index": m.get("sort_index", 0)
        }
        for m in enabled_models
    ]

    # 存储模型队列
    task["model_queue"] = model_queue

    # 辩论历史
    responses = []
    # 用户最近一次追加意见，最终记入终审报告
    user_notes_for_report = ""

    try:
        for round_num in range(1, task["target_rounds"] + 1):
            task["current_round"] = round_num

            # 本轮生效的用户追加意见（上一轮末 MODIFY 注入，本轮所有辩驳者可见）
            current_modify = task.pop("pending_user_modify", "") or ""

            # 通知客户端当前轮次
            await manager.send_message(task_id, {
                "type": "state_change",
                "old_state": task.get("state", "INIT"),
                "new_state": "MODEL_GENERATING",
                "current_round": round_num,
                "task_id": task_id
            })
            task["state"] = "MODEL_GENERATING"

            # 遍历模型
            for model_idx, model_info in enumerate(model_queue):
                task["current_model_index"] = model_idx
                task["current_model_name"] = model_info.get("model_name", "")

                # 角色规则：
                # - 第1轮第1个模型 = initiator (立论者)，其余全部 = evolver (辩驳者)
                # - 第2轮及以后：所有模型都是辩驳者，针对上一篇发言核查与反驳
                # - 全部轮次结束后：队列末位模型额外生成终审报告（不算一轮）
                if round_num == 1 and model_idx == 0:
                    role = "initiator"
                    role_display = "立论者"
                else:
                    role = "evolver"
                    role_display = "辩驳者"

                task["current_role"] = role_display

                # 构建 Prompt
                if role == "initiator":
                    messages = prompt_engine.build_initiator_prompt(
                        user_requirement=task["requirement"],
                        context_history=""
                    )
                else:  # evolver 辩驳者
                    last_resp = responses[-1] if responses else None
                    previous_role = last_resp.get("role_display", "立论者") if last_resp else "立论者"
                    previous_content = last_resp.get("content", "") if last_resp else ""
                    messages = prompt_engine.build_evolver_prompt(
                        user_requirement=task["requirement"],
                        previous_role=previous_role,
                        previous_response=previous_content,
                        user_intervention=current_modify
                    )

                # 流式调用 AI 模型并实时推送（C3: 默认走 Agent 循环，可用 USE_AGENT_LOOP=false 切回）
                if settings.USE_AGENT_LOOP:
                    content = await _agent_speech(task_id, model_info, messages)
                    # C4: 工具不可用时标注，辩论不中断
                    if (
                        _last_agent_result is not None
                        and _last_agent_result.verification_status == "unavailable"
                    ):
                        content = content.rstrip() + "\n[注：该条引用未能核实，工具不可用]"
                else:
                    content = await _stream_model(task_id, model_info, messages)
                    globals()["_last_agent_result"] = None

                # 保存响应（A6：usage 优先，无则本地估算；同时写入 token_usage 表）
                is_error = (
                    content.startswith("[错误]")
                    or content.startswith("[调用失败]")
                    or content.startswith("[模型调用失败]")
                )
                usage = get_last_call_usage()
                from core.tokens import calculate_cost

                cost = 0.0 if is_error else calculate_cost(usage, model_info.get("model_name", ""))
                _db_persist(
                    f"save_token_usage(task={task_id}, round={round_num}, model={model_info['id']})",
                    get_db().save_token_usage,
                    task_id,
                    model_info.get("model_name", ""),
                    usage.prompt_tokens,
                    usage.completion_tokens,
                    cost,
                    not usage.is_real,
                )
                response_data = {
                    "model_id": model_info["id"],
                    "model_name": model_info.get("model_name", ""),
                    "vendor": model_info.get("vendor", ""),
                    "role": role,
                    "role_display": role_display,
                    "content": content,
                    "round_num": round_num,
                    "model_index": model_idx,
                    "timestamp": datetime.now().isoformat(),
                    "tokens_used": usage.total_tokens,
                    # C4: 每条发言带验证状态（verified / unverified / unavailable）
                    "verification_status": (
                        _last_agent_result.verification_status
                        if settings.USE_AGENT_LOOP and _last_agent_result is not None
                        else "unverified"
                    ),
                }
                # D5: 从发言解析段落级引用，落库并随 model_response 推送前端
                citations = parse_citations(content) + parse_uncertain(content) + parse_conflicts(content)
                citations.sort(key=lambda c: c["start_offset"])
                response_data["citations"] = citations

                task["total_tokens"] = task.get("total_tokens", 0) + usage.total_tokens
                responses.append(response_data)
                task["responses"] = responses

                _db_persist(
                    f"save_model_response(task={task_id}, round={round_num}, model={model_info['id']})",
                    get_db().save_model_response,
                    task_id,
                    ModelResponseRecord(
                        model_id=model_info["id"],
                        model_name=model_info.get("model_name", ""),
                        vendor=model_info.get("vendor", ""),
                        role=RoleType(role),
                        content=content,
                        tokens_used=usage.total_tokens,
                        status=ModelStatus.FAILED if is_error else ModelStatus.SUCCESS,
                        error_message=content[:200] if is_error else None,
                    ),
                    round_num,
                    model_idx,
                    citations=citations,
                )

                # C3: 落库 Agent 循环产生的工具调用记录
                if settings.USE_AGENT_LOOP and _last_agent_result is not None:
                    tool_calls_for_db = [
                        {
                            "tool_name": r.tool_name,
                            "arguments": {},
                            "result": r.result if r.success else r.error,
                            "is_error": not r.success,
                        }
                        for r in _last_agent_result.tool_results
                    ]
                    _db_persist(
                        f"save_tool_calls(task={task_id}, round={round_num})",
                        get_db().save_tool_calls,
                        task_id,
                        tool_calls_for_db,
                        round_num,
                        model_idx,
                    )

                # 通知流式完成（model_response 触发前端合并到同一 bubble）
                await manager.send_message(task_id, {
                    "type": "model_response",
                    "round": round_num,
                    "model_index": model_idx,
                    "model_name": model_info.get("model_name", ""),
                    "vendor": model_info.get("vendor", ""),
                    "role": role_display,
                    "content": content,
                    "is_error": is_error,
                    "task_id": task_id,
                    "verification_status": response_data["verification_status"],
                    "citations": citations,
                })

                await asyncio.sleep(0.5)

            # 轮次完成，等待用户干预
            task["state"] = "WAITING_USER"
            await manager.send_message(task_id, {
                "type": "state_change",
                "old_state": "MODEL_GENERATING",
                "new_state": "WAITING_USER",
                "current_round": round_num,
                "task_id": task_id
            })

            # 等待用户干预 - 轮询 last_interrupt 直到用户操作
            while True:
                await asyncio.sleep(0.5)  # 每 500ms 检查一次

                if task.get("last_interrupt"):
                    interrupt = task["last_interrupt"]
                    action = interrupt.get("action", "CONTINUE")

                    # 干预记录落库
                    _db_persist(
                        f"save_intervention(task={task_id}, round={round_num}, action={action})",
                        get_db().save_intervention,
                        task_id,
                        InterventionRecord(
                            round=round_num,
                            model_index=task.get("current_model_index", 0),
                            action=InterventionAction(action),
                            content=interrupt.get("content"),
                        ),
                    )

                    if action == "STOP":
                        task["state"] = "ALL_FINISH"
                        _db_persist("update_task(CANCELLED)", get_db().update_task,
                                    task_id, status=DBTaskStatus.CANCELLED, completed_at=datetime.now())
                        await manager.send_message(task_id, {
                            "type": "state_change",
                            "old_state": "WAITING_USER",
                            "new_state": "ALL_FINISH",
                            "task_id": task_id
                        })
                        return
                    elif action == "MODIFY":
                        # 将用户的修改内容传递给下一轮
                        user_modify_content = interrupt.get("content", "")
                        await manager.send_message(task_id, {
                            "type": "user_intervention",
                            "action": "MODIFY",
                            "content": user_modify_content,
                            "task_id": task_id
                        })
                        # 注入到下一轮所有辩驳者的 prompt 中，并记入最终终审报告
                        task["pending_user_modify"] = user_modify_content
                        user_notes_for_report = user_modify_content
                    # 继续 (CONTINUE) - 用户点击了继续按钮

                    task["last_interrupt"] = None
                    break  # 退出等待循环，进入下一轮

                # 如果是最后一轮且没有更多轮次，直接生成总结
                if round_num == task["target_rounds"]:
                    break  # 退出等待循环，生成总结

            # 如果是最后一轮，生成总结
            if round_num == task["target_rounds"]:
                task["state"] = "MODEL_GENERATING"

                validator_model = model_queue[-1]
                debate_history = prompt_engine.build_debate_history(responses)
                summary_messages = prompt_engine.build_validator_prompt(
                    user_requirement=task["requirement"],
                    debate_history=debate_history,
                    user_final_notes=user_notes_for_report
                )

                final_report = await _call_model(validator_model, summary_messages)
                task["final_report"] = final_report
                task["state"] = "ALL_FINISH"
                _db_persist("update_task(COMPLETED)", get_db().update_task,
                            task_id, status=DBTaskStatus.COMPLETED, total_rounds=task["target_rounds"],
                            final_conclusion=final_report, completed_at=datetime.now())

                await manager.send_message(task_id, {
                    "type": "state_change",
                    "old_state": "MODEL_GENERATING",
                    "new_state": "ALL_FINISH",
                    "final_report": final_report,
                    "task_id": task_id
                })

    except Exception as e:
        task["state"] = "ERROR"
        task["error"] = str(e)
        _db_persist("update_task(FAILED)", get_db().update_task, task_id, status=DBTaskStatus.FAILED)
        await manager.send_message(task_id, {
            "type": "error",
            "error": str(e),
            "task_id": task_id
        })


async def _agent_speech(task_id: str, model_info: dict, messages: list) -> str:
    """C3: 通过 Agent 循环生成一次模型发言。

    model_caller 复用 _stream_model（保留流式 UX），并把流式返回的 tool_calls
    转成 ModelReply。ToolRegistry 当前未接真实 MCP（Windows stdio 限制），
    因此默认只有工具描述被传给模型；模型不发起 tool_calls 时一轮即收敛。
    """
    from api.routes.stream_helper import set_last_tool_calls
    from core.tool_registry import ToolRegistry
    from core.trace import TraceRecorder

    registry = ToolRegistry()  # C1 抽象；C4 接入 MCP server 后替换

    # C7: trace sink —— 落库 + 实时推送到前端
    def trace_sink(event) -> None:
        _db_persist("save_trace_event", get_db().save_trace_event, event)
        asyncio.create_task(
            manager.send_message(
                task_id, {"type": "trace", "task_id": task_id, "event": event.to_dict()}
            )
        )

    recorder = TraceRecorder(
        task_id=task_id,
        model_name=model_info.get("model_name", ""),
        sinks=[trace_sink],
    )

    # C8: 工具三态推送（running → success/error）到前端折叠面板
    def tool_event_sink(event: dict) -> None:
        asyncio.create_task(
            manager.send_message(
                task_id, {"type": "tool_call", "task_id": task_id, **event}
            )
        )

    async def caller(loop_messages: list, openai_tools: list) -> ModelReply:
        set_last_tool_calls([])
        # 兼容旧版 _stream_model mock（部分测试/调用方签名无 tools 参数）：
        # 用 try/except TypeError 回退，工具描述仍由 agent_loop 管理。
        try:
            text = await _stream_model(task_id, model_info, loop_messages, tools=openai_tools)
        except TypeError as exc:
            if "unexpected keyword argument 'tools'" not in str(exc):
                raise
            text = await _stream_model(task_id, model_info, loop_messages)
        return ModelReply(text=text, tool_calls=get_last_tool_calls())

    result = await agent_loop(
        messages,
        caller,
        tool_registry=registry,
        max_steps=settings.AGENT_MAX_STEPS,
        token_budget=settings.AGENT_TOKEN_BUDGET,
        max_concurrent_tools=settings.AGENT_MAX_CONCURRENT_TOOLS,
        permission_callback=make_permission_callback(task_id),
        state_callback=make_state_callback(task_id),
        trace_recorder=recorder,
        tool_event_callback=tool_event_sink,
    )
    # C4: 记录终止原因与验证状态
    logger.info(
        "agent speech: model=%s steps=%d tool_calls=%d termination=%s verification=%s",
        model_info.get("model_name", ""),
        result.steps,
        result.tool_call_count,
        result.termination,
        result.verification_status,
    )
    global _last_agent_result
    _last_agent_result = result
    return result.text


async def _call_model(model_info: dict, messages: list) -> str:
    """调用 AI 模型"""
    import httpx

    vendor = model_info.get("vendor", "").lower()
    model_name = model_info.get("model_name", "")
    api_key = resolve_api_key(model_info, models_storage_crypto)
    base_url = model_info.get("base_url", "")
    global _last_call_usage
    _last_call_usage = Usage()

    def _finish(data: Optional[dict], text: str) -> str:
        """记录 usage（真实优先，否则估算），返回文本。"""
        global _last_call_usage
        _last_call_usage = resolve_usage(data, messages, text)
        return text

    if not api_key:
        return f"[错误] {model_info.get('model_name', '未知模型')} 的 API Key 未设置，请在设置中配置"

    try:
        if vendor in ("openai", "deepseek", "groq"):
            # OpenAI 兼容接口
            if not base_url or not base_url.strip():
                return f"[错误] {model_name} 的 API 端点未设置，请在设置中填写中转站或官方 API 地址"
            # 确保 base_url 包含 /v1 路径
            base = base_url.rstrip('/')
            if not base.endswith('/v1') and not base.endswith('/v1/'):
                base = base + '/v1'
            url = f"{base}/chat/completions"
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            }
            payload = {
                "model": model_name,
                "messages": messages,
                "temperature": TEMPERATURE,
                "max_tokens": MAX_TOKENS
            }

            async with httpx.AsyncClient(timeout=120) as client:
                response = await client.post(url, headers=headers, json=payload)

                if response.status_code == 200:
                    data = response.json()
                    return _finish(data, data["choices"][0]["message"]["content"])
                else:
                    error_msg = response.text[:200] if response.text else f"HTTP {response.status_code}"
                    return f"[调用失败] {error_msg}"

        elif vendor in ("anthropic", "claude"):
            # Anthropic Claude 接口
            # 从 messages 中提取 system 和 content
            system_prompt = ""
            user_messages = []
            for msg in messages:
                if msg.get("role") == "system":
                    system_prompt = msg.get("content", "")
                else:
                    user_messages.append({
                        "role": msg.get("role", "user"),
                        "content": msg.get("content", "")
                    })

            # 如果配置了 base_url（中转站），使用 OpenAI 兼容格式
            if base_url and base_url.strip():
                base = base_url.rstrip('/')
                if not base.endswith('/v1') and not base.endswith('/v1/'):
                    base = base + '/v1'
                url = f"{base}/chat/completions"
                headers = {
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json"
                }
                payload = {
                    "model": model_name,
                    "messages": messages,  # 保留原始格式（可能包含 system）
                    "temperature": TEMPERATURE,
                    "max_tokens": MAX_TOKENS
                }
            else:
                # 原生 Anthropic API
                url = "https://api.anthropic.com/v1/messages"
                headers = {
                    "x-api-key": api_key,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json"
                }
                payload = {
                    "model": model_name,
                    "messages": user_messages,
                    "system": system_prompt,
                    "temperature": TEMPERATURE,
                    "max_tokens": MAX_TOKENS
                }

            async with httpx.AsyncClient(timeout=120) as client:
                response = await client.post(url, headers=headers, json=payload)

                if response.status_code == 200:
                    data = response.json()
                    # 根据 URL 格式判断响应格式
                    if base_url and base_url.strip():
                        # OpenAI 兼容格式
                        return _finish(data, data["choices"][0]["message"]["content"])
                    else:
                        # 原生 Anthropic 格式
                        return _finish(data, data["content"][0]["text"])
                else:
                    error_msg = response.text[:200] if response.text else f"HTTP {response.status_code}"
                    return f"[调用失败] {error_msg}"

        elif vendor in ("dashscope", "ali"):
            # 阿里通义千问
            url = "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            }
            payload = {
                "model": model_name,
                "messages": messages,
                "temperature": TEMPERATURE,
                "max_tokens": MAX_TOKENS
            }

            async with httpx.AsyncClient(timeout=120) as client:
                response = await client.post(url, headers=headers, json=payload)

                if response.status_code == 200:
                    data = response.json()
                    return _finish(data, data["choices"][0]["message"]["content"])
                else:
                    error_msg = response.text[:200] if response.text else f"HTTP {response.status_code}"
                    return f"[调用失败] {error_msg}"

        elif vendor in ("volcengine", "douyin"):
            # 火山引擎豆包
            base_url = base_url or "https://ark.cn-beijing.volces.com/api/v3"
            url = f"{base_url.rstrip('/')}/chat/completions"
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            }
            payload = {
                "model": model_name,
                "messages": messages,
                "temperature": TEMPERATURE,
                "max_tokens": MAX_TOKENS
            }

            async with httpx.AsyncClient(timeout=120) as client:
                response = await client.post(url, headers=headers, json=payload)

                if response.status_code == 200:
                    data = response.json()
                    return _finish(data, data["choices"][0]["message"]["content"])
                else:
                    error_msg = response.text[:200] if response.text else f"HTTP {response.status_code}"
                    return f"[调用失败] {error_msg}"

        else:
            return f"[错误] 不支持的厂商: {vendor}"

    except httpx.TimeoutException:
        return "[错误] 请求超时，请检查网络连接或增加超时时间"
    except json.JSONDecodeError:
        return "[错误] API 返回了非 JSON 格式的响应，请检查 API 地址、API Key 是否正确"
    except Exception as e:
        err_str = str(e)
        if "Expecting value" in err_str or "JSONDecodeError" in err_str:
            return "[错误] API 返回了非 JSON 格式的响应，请检查 API 地址、API Key 是否正确"
        return f"[错误] {err_str[:200]}"
