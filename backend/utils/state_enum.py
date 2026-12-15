"""
TruthSeeker 状态枚举定义
定义了应用的所有可能状态，用于状态机流转控制
"""

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class AppState(str, Enum):
    """应用主状态枚举"""
    INIT = "INIT"                      # 初始配置状态
    MODEL_GENERATING = "MODEL_GENERATING"  # 模型正在生成
    WAITING_USER = "WAITING_USER"      # 等待用户干预
    WAITING_TOOL_PERMISSION = "WAITING_TOOL_PERMISSION"  # C6: 等待用户确认工具调用
    USER_MODIFY = "USER_MODIFY"        # 用户正在修改/追加意见
    NEXT_MODEL = "NEXT_MODEL"           # 进入下一模型
    RESUMING = "RESUMING"              # 断点恢复中
    ALL_FINISH = "ALL_FINISH"          # 全部完成
    ERROR = "ERROR"                    # 错误状态
    PAUSED = "PAUSED"                  # 暂停状态


class TaskStatus(str, Enum):
    """任务执行状态"""
    PENDING = "PENDING"                # 待执行
    RUNNING = "RUNNING"                # 执行中
    WAITING = "WAITING"                # 等待中
    COMPLETED = "COMPLETED"             # 已完成
    CANCELLED = "CANCELLED"            # 已取消
    FAILED = "FAILED"                  # 失败


class ModelStatus(str, Enum):
    """模型状态"""
    IDLE = "IDLE"                      # 空闲
    GENERATING = "GENERATING"          # 生成中
    SUCCESS = "SUCCESS"                # 成功
    FAILED = "FAILED"                  # 失败
    DISABLED = "DISABLED"              # 已禁用


class InterventionAction(str, Enum):
    """用户干预动作"""
    CONTINUE = "CONTINUE"              # 继续下一模型
    MODIFY = "MODIFY"                  # 追加修改意见
    STOP = "STOP"                      # 手动终止


class RoleType(str, Enum):
    """角色类型"""
    INITIATOR = "initiator"            # 立论者
    EVOLVER = "evolver"                # 进化者
    VALIDATOR = "validator"            # 终审者
    COMPRESSOR = "compressor"          # 压缩器


class SessionContext(BaseModel):
    """会话上下文状态"""
    session_id: str = Field(default_factory=lambda: datetime.now().strftime("%Y%m%d%H%M%S"))
    task_id: Optional[str] = None
    current_round: int = 0
    current_model_index: int = 0
    total_models: int = 0
    state: AppState = AppState.INIT
    task_status: TaskStatus = TaskStatus.PENDING

    # 用户输入
    user_requirement: str = ""

    # 历史记录
    debate_history: list = Field(default_factory=list)
    user_interventions: list = Field(default_factory=list)

    # 压缩相关
    compressed_context: Optional[str] = None
    last_compress_round: int = 0

    # 断点信息
    last_checkpoint_round: int = 0
    last_checkpoint_model_index: int = 0
    checkpoint_timestamp: Optional[datetime] = None


class ModelResponse(BaseModel):
    """模型响应数据结构"""
    model_id: str
    model_name: str
    vendor: str
    role: RoleType
    content: str
    timestamp: datetime = Field(default_factory=datetime.now)
    tokens_used: int = 0
    status: ModelStatus = ModelStatus.SUCCESS
    error_message: Optional[str] = None


class InterventionRecord(BaseModel):
    """干预记录"""
    round: int
    model_index: int
    action: InterventionAction
    content: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.now)


class TaskSummary(BaseModel):
    """任务摘要（用于历史记录列表）"""
    task_id: str
    title: str
    requirement_preview: str
    created_at: datetime
    completed_at: Optional[datetime] = None
    total_rounds: int
    models_used: int
    status: TaskStatus
    final_conclusion: Optional[str] = None
