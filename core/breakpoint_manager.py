"""
断点续传管理模块
负责保存和恢复辩论会话状态
"""

import json
import logging
from typing import Optional, Dict, Any, List
from datetime import datetime
from dataclasses import dataclass, field, asdict

from db.database import get_db
from utils.state_enum import AppState, TaskStatus, SessionContext, ModelResponse, InterventionRecord

logger = logging.getLogger(__name__)


@dataclass
class Breakpoint:
    """断点快照"""
    task_id: str
    session_id: str
    
    # 状态信息
    current_state: AppState
    current_round: int = 0
    current_model_index: int = 0
    total_models: int = 0
    
    # 用户输入
    user_requirement: str = ""
    
    # 历史数据
    debate_history: List[Dict[str, Any]] = field(default_factory=list)
    user_interventions: List[Dict[str, Any]] = field(default_factory=list)
    compressed_context: Optional[str] = None
    
    # 模型队列快照
    model_queue_snapshot: List[Dict[str, Any]] = field(default_factory=list)
    
    # 时间戳
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    # 元数据
    total_rounds: int = 0
    target_rounds: int = 3
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        data = asdict(self)
        data["current_state"] = self.current_state.value if isinstance(self.current_state, AppState) else self.current_state
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Breakpoint":
        """从字典创建"""
        if "current_state" in data and isinstance(data["current_state"], str):
            data["current_state"] = AppState(data["current_state"])
        return cls(**data)


class BreakpointManager:
    """
    断点续传管理器
    
    功能：
    1. 创建断点快照
    2. 保存到 SQLite
    3. 恢复会话
    4. 管理多个断点
    """
    
    def __init__(self):
        self.db = get_db()
        self.current_breakpoint: Optional[Breakpoint] = None
    
    def create_breakpoint(
        self,
        task_id: str,
        session: SessionContext,
        model_queue: List[Any] = None
    ) -> Breakpoint:
        """
        创建新断点
        
        Args:
            task_id: 任务 ID
            session: 会话上下文
            model_queue: 模型队列快照
        
        Returns:
            创建的断点对象
        """
        breakpoint = Breakpoint(
            task_id=task_id,
            session_id=session.session_id,
            current_state=session.state,
            current_round=session.current_round,
            current_model_index=session.current_model_index,
            total_models=session.total_models,
            user_requirement=session.user_requirement,
            debate_history=session.debate_history,
            user_interventions=[
                asdict(intervention) if hasattr(intervention, '__dict__') else intervention
                for intervention in session.user_interventions
            ],
            compressed_context=session.compressed_context,
            model_queue_snapshot=[
                asdict(model) if hasattr(model, '__dict__') else model
                for model in (model_queue or [])
            ],
            total_rounds=session.current_round,
            target_rounds=session.total_models  # 暂用总数作为轮次
        )
        
        self.current_breakpoint = breakpoint
        logger.info(f"Created breakpoint for task {task_id}")
        
        return breakpoint
    
    def save_breakpoint(self) -> bool:
        """保存当前断点到数据库"""
        if not self.current_breakpoint:
            logger.warning("No breakpoint to save")
            return False
        
        try:
            # 更新会话上下文
            session = SessionContext(
                session_id=self.current_breakpoint.session_id,
                task_id=self.current_breakpoint.task_id,
                current_round=self.current_breakpoint.current_round,
                current_model_index=self.current_breakpoint.current_model_index,
                total_models=self.current_breakpoint.total_models,
                state=self.current_breakpoint.current_state,
                user_requirement=self.current_breakpoint.user_requirement,
                debate_history=self.current_breakpoint.debate_history,
                user_interventions=self.current_breakpoint.user_interventions,
                compressed_context=self.current_breakpoint.compressed_context
            )
            
            success = self.db.save_checkpoint(
                task_id=self.current_breakpoint.task_id,
                session=session,
                debate_history=self.current_breakpoint.debate_history
            )
            
            if success:
                self.current_breakpoint.updated_at = datetime.now().isoformat()
                logger.info(f"Breakpoint saved for task {self.current_breakpoint.task_id}")
            
            return success
            
        except Exception as e:
            logger.error(f"Failed to save breakpoint: {e}")
            return False
    
    def load_breakpoint(self, task_id: str) -> Optional[Breakpoint]:
        """
        从数据库加载断点
        
        Args:
            task_id: 任务 ID
        
        Returns:
            加载的断点对象，如果不存在返回 None
        """
        try:
            checkpoint_data = self.db.load_checkpoint(task_id)
            
            if not checkpoint_data:
                logger.info(f"No checkpoint found for task {task_id}")
                return None
            
            # 解析 session_context（兼容空字符串或无效 JSON）
            session_json = checkpoint_data.get("session_context", "{}")
            try:
                session_data = json.loads(session_json) if isinstance(session_json, str) and session_json.strip() else {}
            except (json.JSONDecodeError, ValueError):
                session_data = {}
            
            # 构建断点
            breakpoint = Breakpoint(
                task_id=task_id,
                session_id=session_data.get("session_id", ""),
                current_state=AppState(session_data.get("state", AppState.INIT.value)),
                current_round=session_data.get("current_round", 0),
                current_model_index=session_data.get("current_model_index", 0),
                total_models=session_data.get("total_models", 0),
                user_requirement=session_data.get("user_requirement", ""),
                debate_history=session_data.get("debate_history", []),
                user_interventions=session_data.get("user_interventions", []),
                compressed_context=session_data.get("compressed_context")
            )
            
            # 解析 debate_history（兼容空字符串或无效 JSON）
            debate_history_raw = checkpoint_data.get("debate_history", "[]")
            try:
                if isinstance(debate_history_raw, str) and debate_history_raw.strip():
                    breakpoint.debate_history = json.loads(debate_history_raw)
                else:
                    breakpoint.debate_history = debate_history_raw if isinstance(debate_history_raw, list) else []
            except (json.JSONDecodeError, ValueError):
                breakpoint.debate_history = []
            
            self.current_breakpoint = breakpoint
            logger.info(f"Loaded breakpoint for task {task_id}")
            
            return breakpoint
            
        except Exception as e:
            logger.error(f"Failed to load checkpoint: {e}")
            return None
    
    def restore_session(self, breakpoint: Breakpoint) -> SessionContext:
        """
        从断点恢复会话上下文
        
        Args:
            breakpoint: 断点对象
        
        Returns:
            恢复后的会话上下文
        """
        session = SessionContext(
            session_id=breakpoint.session_id,
            task_id=breakpoint.task_id,
            current_round=breakpoint.current_round,
            current_model_index=breakpoint.current_model_index,
            total_models=breakpoint.total_models,
            state=breakpoint.current_state,
            user_requirement=breakpoint.user_requirement,
            debate_history=breakpoint.debate_history,
            user_interventions=[
                InterventionRecord(**iv) if isinstance(iv, dict) else iv
                for iv in breakpoint.user_interventions
            ],
            compressed_context=breakpoint.compressed_context
        )
        
        logger.info(
            f"Restored session {session.session_id}: "
            f"round={session.current_round}, "
            f"model_index={session.current_model_index}, "
            f"state={session.state}"
        )
        
        return session
    
    def delete_breakpoint(self, task_id: str) -> bool:
        """删除断点"""
        success = self.db.delete_checkpoint(task_id)
        if success and self.current_breakpoint and self.current_breakpoint.task_id == task_id:
            self.current_breakpoint = None
        return success
    
    def get_latest_task_id(self) -> Optional[str]:
        """获取最新断点对应的任务 ID"""
        return self.db.get_latest_checkpoint_task_id()
    
    def update_progress(
        self,
        current_round: int = None,
        current_model_index: int = None,
        new_response: Dict[str, Any] = None,
        new_intervention: Dict[str, Any] = None
    ) -> bool:
        """
        更新断点进度
        
        Args:
            current_round: 当前轮次
            current_model_index: 当前模型索引
            new_response: 新增的模型响应
            new_intervention: 新增的用户干预
        
        Returns:
            是否更新成功
        """
        if not self.current_breakpoint:
            return False
        
        if current_round is not None:
            self.current_breakpoint.current_round = current_round
        if current_model_index is not None:
            self.current_breakpoint.current_model_index = current_model_index
        
        if new_response:
            self.current_breakpoint.debate_history.append(new_response)
        
        if new_intervention:
            self.current_breakpoint.user_interventions.append(new_intervention)
        
        self.current_breakpoint.updated_at = datetime.now().isoformat()
        
        # 自动保存
        return self.save_breakpoint()
    
    def has_checkpoint(self, task_id: str) -> bool:
        """检查是否存在断点"""
        return self.db.load_checkpoint(task_id) is not None


class ResumableSession:
    """
    可恢复会话封装
    
    提供上下文管理器，自动处理断点保存
    """
    
    def __init__(self, manager: BreakpointManager, auto_save: bool = True):
        self.manager = manager
        self.auto_save = auto_save
        self._is_active = False
    
    def __enter__(self) -> "ResumableSession":
        self._is_active = True
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.auto_save and self._is_active:
            self.manager.save_breakpoint()
        return False
    
    def update(self, **kwargs):
        """更新断点"""
        if self._is_active:
            self.manager.update_progress(**kwargs)
    
    def checkpoint(self):
        """手动保存断点"""
        if self._is_active:
            self.manager.save_breakpoint()


# 全局断点管理器实例
_breakpoint_manager: Optional[BreakpointManager] = None


def get_breakpoint_manager() -> BreakpointManager:
    """获取断点管理器单例"""
    global _breakpoint_manager
    if _breakpoint_manager is None:
        _breakpoint_manager = BreakpointManager()
    return _breakpoint_manager
