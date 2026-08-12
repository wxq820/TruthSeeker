"""
核心状态机模块
TruthSeeker 的主控中枢，负责状态流转、调度控制和事件处理
"""

import asyncio
import logging
import uuid
from typing import Optional, List, Dict, Any, Callable, Awaitable
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from utils.state_enum import (
    AppState, TaskStatus, ModelStatus, RoleType,
    SessionContext, ModelResponse, InterventionRecord,
    InterventionAction
)
from core.model_gateway import get_gateway, LLMResponse
from core.prompt_engine import get_prompt_engine
from core.context_compressor import get_compressor
from core.breakpoint_manager import get_breakpoint_manager
from db.database import get_db

logger = logging.getLogger(__name__)


class StateTransitionError(Exception):
    """状态转换错误"""
    pass


@dataclass
class DebateTask:
    """辩论任务"""
    task_id: str
    title: str
    requirement: str
    target_rounds: int
    model_queue: List[Dict[str, Any]]
    
    # 执行状态
    status: TaskStatus = TaskStatus.PENDING
    current_round: int = 0
    current_model_index: int = 0
    
    # 历史数据
    responses: List[Dict[str, Any]] = field(default_factory=list)
    interventions: List[Dict[str, Any]] = field(default_factory=list)
    
    # 时间戳
    created_at: datetime = field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None
    
    # 最终结果
    final_report: Optional[str] = None


@dataclass
class StateHandler:
    """状态处理器"""
    state: AppState
    on_enter: Optional[Callable[[], None]] = None
    on_exit: Optional[Callable[[], None]] = None
    can_transition_to: List[AppState] = field(default_factory=list)


class TruthSeekerStateMachine:
    """
    TruthSeeker 核心状态机
    
    管理辩论系统的所有状态流转：
    - INIT: 初始配置状态
    - MODEL_GENERATING: 模型正在生成
    - WAITING_USER: 等待用户干预
    - USER_MODIFY: 用户正在修改
    - NEXT_MODEL: 进入下一模型
    - RESUMING: 断点恢复中
    - ALL_FINISH: 全部完成
    - ERROR: 错误状态
    """
    
    def __init__(
        self,
        session_id: Optional[str] = None,
        on_state_change: Optional[Callable[[AppState, AppState], None]] = None,
        on_output_update: Optional[Callable[[str], None]] = None,
        on_progress: Optional[Callable[[int, int], None]] = None
    ):
        self.session_id = session_id or datetime.now().strftime("%Y%m%d%H%M%S")
        self._task_id = f"task_{self.session_id}"
        
        # 核心组件
        self.gateway = get_gateway()
        self.prompt_engine = get_prompt_engine()
        self.compressor = get_compressor()
        self.breakpoint_manager = get_breakpoint_manager()
        self.db = get_db()
        
        # 回调
        self.on_state_change = on_state_change
        self.on_output_update = on_output_update
        self.on_progress = on_progress
        
        # 状态
        self._state = AppState.INIT
        self._task: Optional[DebateTask] = None
        
        # Session State (用于 Streamlit)
        self._session_context: Optional[SessionContext] = None
        
        # 流式输出
        self._streaming_content = ""
        self._is_streaming = False
        
        logger.info(f"StateMachine initialized: {self.session_id}")
    
    @property
    def state(self) -> AppState:
        """获取当前状态"""
        return self._state
    
    @state.setter
    def state(self, new_state: AppState):
        """设置状态（带验证）"""
        if new_state == self._state:
            return
        
        old_state = self._state
        logger.info(f"State transition: {old_state} -> {new_state}")
        
        self._state = new_state
        
        # 触发回调
        if self.on_state_change:
            self.on_state_change(old_state, new_state)
    
    @property
    def task(self) -> Optional[DebateTask]:
        return self._task
    
    @property
    def session_context(self) -> SessionContext:
        """获取或创建会话上下文"""
        if self._session_context is None:
            self._session_context = SessionContext(
                session_id=self.session_id,
                task_id=self._task_id,
                state=self._state
            )
        return self._session_context
    
    def initialize_task(
        self,
        requirement: str,
        title: str = "",
        target_rounds: int = 3,
        model_queue: Optional[List[Dict[str, Any]]] = None
    ) -> DebateTask:
        """
        初始化辩论任务
        
        Args:
            requirement: 用户需求
            title: 任务标题
            target_rounds: 目标轮次
            model_queue: 模型队列
        
        Returns:
            创建的任务对象
        """
        if not model_queue:
            model_queue = self._get_default_model_queue()
        
        self._task = DebateTask(
            task_id=self._task_id,
            title=title or requirement[:50],
            requirement=requirement,
            target_rounds=target_rounds,
            model_queue=model_queue
        )
        
        # 更新 session context
        self.session_context.task_id = self._task_id
        self.session_context.user_requirement = requirement
        self.session_context.total_models = len(model_queue)
        self.session_context.state = self._state
        
        # 保存到数据库
        self.db.create_task(self._task_id, self._task.title, requirement)
        
        logger.info(f"Task initialized: {self._task_id}")
        return self._task
    
    def _get_default_model_queue(self) -> List[Dict[str, Any]]:
        """获取默认模型队列"""
        enabled_models = self.gateway.get_sorted_models()
        return [
            {
                "id": m.id,
                "vendor": m.vendor,
                "model_name": m.model_name,
                "api_key": m.api_key,
                "base_url": m.base_url,
                "enable": m.enable,
                "sort_index": m.sort_index
            }
            for m in enabled_models
        ]
    
    # ==================== 状态转换方法 ====================
    
    def can_start(self) -> bool:
        """检查是否可以开始任务"""
        return (
            self._state == AppState.INIT and
            self._task is not None and
            len([m for m in self._task.model_queue if m.get("enable", True)]) > 0
        )
    
    async def start(self) -> bool:
        """
        开始辩论任务
        
        Returns:
            是否成功开始
        """
        if not self.can_start():
            logger.error("Cannot start: prerequisites not met")
            return False
        
        try:
            self.state = AppState.MODEL_GENERATING
            self._task.status = TaskStatus.RUNNING
            
            # 创建断点
            self._save_checkpoint()
            
            # 开始第一轮
            self._task.current_round = 1
            self._task.current_model_index = 0
            
            # 执行第一个模型
            await self._execute_current_model()
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to start: {e}")
            self.state = AppState.ERROR
            return False
    
    async def _execute_current_model(self):
        """执行当前模型"""
        if not self._task:
            return
        
        model_queue = [m for m in self._task.model_queue if m.get("enable", True)]
        
        if self._task.current_model_index >= len(model_queue):
            # 队列执行完毕，进入下一轮
            await self._on_round_complete()
            return
        
        current_model = model_queue[self._task.current_model_index]
        model_id = current_model.get("id")
        
        # 确定角色
        role = self._determine_role(self._task.current_model_index, len(model_queue))
        
        # 构建消息
        messages = await self._build_model_messages(current_model, role)
        
        # 执行
        self._is_streaming = True
        self._streaming_content = ""
        
        try:
            response = await self.gateway.achat(
                model_id=model_id,
                messages=messages,
                temperature=0.7,
                max_tokens=4096
            )
            
            self._is_streaming = False
            
            if response.error:
                logger.error(f"Model error: {response.error}")
                await self._on_model_error(current_model, role, response.error)
                return
            
            # 保存响应
            response_data = {
                "model_id": model_id,
                "model_name": current_model.get("model_name", ""),
                "vendor": current_model.get("vendor", ""),
                "role": role.value,
                "content": response.content,
                "round_num": self._task.current_round,
                "model_index": self._task.current_model_index,
                "tokens_used": response.tokens_used,
                "status": ModelStatus.SUCCESS.value,
                "timestamp": datetime.now().isoformat()
            }
            
            self._task.responses.append(response_data)
            
            # 保存到数据库
            model_response = ModelResponse(
                model_id=model_id,
                model_name=response_data["model_name"],
                vendor=response_data["vendor"],
                role=role,
                content=response.content,
                tokens_used=response.tokens_used
            )
            self.db.save_model_response(self._task_id, model_response, self._task.current_round, self._task.current_model_index)
            
            # 更新进度回调
            if self.on_progress:
                self.on_progress(self._task.current_model_index + 1, len(model_queue))
            
            # 进入等待用户状态
            self.state = AppState.WAITING_USER
            self._save_checkpoint()
            
        except Exception as e:
            logger.error(f"Model execution error: {e}")
            self._is_streaming = False
            await self._on_model_error(current_model, role, str(e))
    
    async def _build_model_messages(self, model: Dict, role: RoleType) -> List[Dict]:
        """构建模型消息"""
        messages = []
        
        if role == RoleType.INITIATOR:
            # 立论者
            messages = self.prompt_engine.build_initiator_prompt(
                user_requirement=self._task.requirement,
                context_history=""
            )
        
        elif role == RoleType.EVOLVER:
            # 进化者
            previous_response = self._get_last_response()
            previous_role = self._get_last_role()
            user_intervention = self._get_latest_intervention()
            
            messages = self.prompt_engine.build_evolver_prompt(
                previous_role=previous_role,
                previous_response=previous_response,
                user_intervention=user_intervention
            )
        
        elif role == RoleType.VALIDATOR:
            # 终审者
            debate_history = self.prompt_engine.build_debate_history(
                self._task.responses
            )
            
            messages = self.prompt_engine.build_validator_prompt(
                user_requirement=self._task.requirement,
                debate_history=debate_history,
                user_final_notes=self._get_latest_intervention()
            )
        
        return messages
    
    def _determine_role(self, model_index: int, total_models: int) -> RoleType:
        """确定模型角色"""
        if total_models == 1:
            return RoleType.VALIDATOR
        elif model_index == 0:
            return RoleType.INITIATOR
        elif model_index == total_models - 1:
            return RoleType.VALIDATOR
        else:
            return RoleType.EVOLVER
    
    def _get_last_response(self) -> str:
        """获取上一条响应内容"""
        if self._task and self._task.responses:
            return self._task.responses[-1].get("content", "")
        return ""
    
    def _get_last_role(self) -> str:
        """获取上一条响应的角色"""
        if self._task and self._task.responses:
            role = self._task.responses[-1].get("role", "")
            return {
                "initiator": "立论专家",
                "evolver": "审查进化者",
                "validator": "终审守门员"
            }.get(role, role)
        return "立论专家"
    
    def _get_latest_intervention(self) -> str:
        """获取最新的用户干预内容"""
        if self._task and self._task.interventions:
            latest = self._task.interventions[-1]
            return latest.get("content", "") or ""
        return ""
    
    async def _on_model_error(self, model: Dict, role: RoleType, error: str):
        """处理模型错误"""
        # 记录错误响应
        if self._task:
            self._task.responses.append({
                "model_id": model.get("id"),
                "model_name": model.get("model_name", ""),
                "vendor": model.get("vendor", ""),
                "role": role.value,
                "content": f"[错误] {error}",
                "round_num": self._task.current_round,
                "model_index": self._task.current_model_index,
                "status": ModelStatus.FAILED.value,
                "error_message": error,
                "timestamp": datetime.now().isoformat()
            })
        
        # 继续下一个模型或进入下一轮
        self._task.current_model_index += 1
        
        if self._task.current_model_index < len([m for m in self._task.model_queue if m.get("enable", True)]):
            await self._execute_current_model()
        else:
            await self._on_round_complete()
    
    async def _on_round_complete(self):
        """处理轮次完成"""
        if not self._task:
            return
        
        model_queue = [m for m in self._task.model_queue if m.get("enable", True)]
        
        # 检查是否达到目标轮次
        if self._task.current_round >= self._task.target_rounds:
            # 进入终审
            await self._generate_final_report()
        else:
            # 等待用户决定
            self.state = AppState.WAITING_USER
            self._save_checkpoint()
    
    async def handle_user_intervention(
        self,
        action: InterventionAction,
        content: Optional[str] = None
    ) -> bool:
        """
        处理用户干预
        
        Args:
            action: 干预动作
            content: 追加内容（如果有）
        
        Returns:
            是否处理成功
        """
        if not self._task or self._state != AppState.WAITING_USER:
            return False
        
        # 记录干预
        if self._state == AppState.WAITING_USER:
            intervention_record = {
                "action": action.value,
                "content": content,
                "round": self._task.current_round,
                "model_index": self._task.current_model_index,
                "timestamp": datetime.now().isoformat()
            }
            self._task.interventions.append(intervention_record)
            
            # 保存到数据库
            self.db.save_intervention(
                self._task_id,
                InterventionRecord(
                    round=self._task.current_round,
                    model_index=self._task.current_model_index,
                    action=action,
                    content=content
                )
            )
        
        if action == InterventionAction.STOP:
            # 手动终止，进入终审
            await self._generate_final_report()
            return True
        
        # 继续下一模型或下一轮
        self.state = AppState.NEXT_MODEL
        
        if content:
            # 有追加内容，将其添加到下一轮
            pass
        
        # 移动到下一模型
        model_queue = [m for m in self._task.model_queue if m.get("enable", True)]
        self._task.current_model_index += 1
        
        if self._task.current_model_index >= len(model_queue):
            # 轮次结束，进入下一轮
            self._task.current_round += 1
            self._task.current_model_index = 0
            
            # 检查 Token 限制，必要时压缩
            await self._check_and_compress()
        else:
            # 执行下一个模型
            self.state = AppState.MODEL_GENERATING
            await self._execute_current_model()
        
        self._save_checkpoint()
        return True
    
    async def _check_and_compress(self):
        """检查并执行上下文压缩"""
        # 计算当前上下文 token 数
        total_content = "\n".join([r.get("content", "") for r in self._task.responses])
        tokens = self.gateway.count_tokens(total_content)
        
        if tokens > self.compressor.token_threshold:
            logger.info(f"Context exceeds threshold ({tokens} tokens), compressing...")
            compression_result = await self.compressor.compress(total_content)
            if compression_result:
                self.session_context.compressed_context = compression_result.get("summary")
                self.session_context.last_compress_round = self._task.current_round
    
    async def _generate_final_report(self):
        """生成最终报告"""
        if not self._task:
            return
        
        self.state = AppState.MODEL_GENERATING
        
        # 使用终审者生成报告
        model_queue = [m for m in self._task.model_queue if m.get("enable", True)]
        
        if model_queue:
            # 找到最后一个启用的模型作为终审者
            validator_model = model_queue[-1]
            
            debate_history = self.prompt_engine.build_debate_history(
                self._task.responses
            )
            
            messages = self.prompt_engine.build_validator_prompt(
                user_requirement=self._task.requirement,
                debate_history=debate_history
            )
            
            try:
                response = await self.gateway.achat(
                    model_id=validator_model.get("id"),
                    messages=messages,
                    temperature=0.3,
                    max_tokens=4096
                )
                
                if response.error:
                    self._task.final_report = f"[报告生成失败] {response.error}"
                else:
                    self._task.final_report = response.content
                    
            except Exception as e:
                logger.error(f"Failed to generate report: {e}")
                self._task.final_report = f"[报告生成失败] {str(e)}"
        else:
            self._task.final_report = "[无可用模型]"
        
        # 完成状态
        self._task.status = TaskStatus.COMPLETED
        self._task.completed_at = datetime.now()
        
        # 更新数据库
        self.db.update_task(
            self._task_id,
            status=TaskStatus.COMPLETED,
            total_rounds=self._task.current_round,
            models_used=len([m for m in self._task.model_queue if m.get("enable", True)]),
            final_conclusion=self._task.final_report,
            completed_at=datetime.now()
        )
        
        # 删除断点
        self.breakpoint_manager.delete_breakpoint(self._task_id)
        
        self.state = AppState.ALL_FINISH
        logger.info(f"Task completed: {self._task_id}")
    
    def _save_checkpoint(self):
        """保存断点"""
        if self._task:
            self.session_context.current_round = self._task.current_round
            self.session_context.current_model_index = self._task.current_model_index
            self.session_context.debate_history = self._task.responses
            self.session_context.user_interventions = [
                InterventionRecord(
                    round=iv.get("round", 0),
                    model_index=iv.get("model_index", 0),
                    action=InterventionAction(iv.get("action", InterventionAction.CONTINUE.value)),
                    content=iv.get("content")
                )
                for iv in self._task.interventions
            ]
        
        self.breakpoint_manager.create_breakpoint(
            task_id=self._task_id,
            session=self.session_context,
            model_queue=self._task.model_queue if self._task else []
        )
        self.breakpoint_manager.save_breakpoint()
    
    async def resume_from_checkpoint(self, task_id: str) -> bool:
        """
        从断点恢复任务
        
        Args:
            task_id: 任务 ID
        
        Returns:
            是否恢复成功
        """
        try:
            self.state = AppState.RESUMING
            
            # 加载断点
            breakpoint = self.breakpoint_manager.load_breakpoint(task_id)
            if not breakpoint:
                logger.error(f"No checkpoint found for {task_id}")
                return False
            
            # 恢复会话
            self.session_context = self.breakpoint_manager.restore_session(breakpoint)
            
            # 恢复任务
            task_data = self.db.get_task(task_id)
            if not task_data:
                return False
            
            responses = self.db.get_task_responses(task_id)
            interventions = self.db.get_task_interventions(task_id)
            
            self._task = DebateTask(
                task_id=task_id,
                title=task_data.get("title", ""),
                requirement=task_data.get("requirement", ""),
                target_rounds=3,
                model_queue=breakpoint.model_queue_snapshot or [],
                current_round=breakpoint.current_round,
                current_model_index=breakpoint.current_model_index,
                responses=responses,
                interventions=interventions
            )
            
            self._task_id = task_id
            self.session_context.task_id = task_id
            
            logger.info(f"Resumed from checkpoint: {task_id}")
            
            # 继续执行
            self.state = AppState.MODEL_GENERATING
            await self._execute_current_model()
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to resume: {e}")
            self.state = AppState.ERROR
            return False
    
    def reset(self):
        """重置状态机"""
        self._state = AppState.INIT
        self._task = None
        self._session_context = None
        self._task_id = f"task_{datetime.now().strftime('%Y%m%d%H%M%S')}"
        logger.info("State machine reset")
    
    def get_current_model(self) -> Optional[Dict]:
        """获取当前执行的模型"""
        if not self._task:
            return None
        
        enabled_models = [m for m in self._task.model_queue if m.get("enable", True)]
        
        if self._task.current_model_index < len(enabled_models):
            return enabled_models[self._task.current_model_index]
        
        return None
    
    def get_progress(self) -> Dict[str, Any]:
        """获取当前进度"""
        if not self._task:
            return {"round": 0, "model": 0, "total": 0, "percent": 0}
        
        enabled_models = [m for m in self._task.model_queue if m.get("enable", True)]
        total_models = len(enabled_models)
        current_model = self._task.current_model_index + 1
        
        # 计算总进度
        completed_models = (self._task.current_round - 1) * total_models + (current_model - 1)
        total_models_in_task = self._task.target_rounds * total_models
        percent = (completed_models / total_models_in_task * 100) if total_models_in_task > 0 else 0
        
        return {
            "round": self._task.current_round,
            "total_rounds": self._task.target_rounds,
            "model": current_model,
            "total_models": total_models,
            "percent": min(percent, 100)
        }


# 全局状态机实例
_state_machine: Optional[TruthSeekerStateMachine] = None


def get_state_machine(
    session_id: Optional[str] = None,
    **kwargs
) -> TruthSeekerStateMachine:
    """获取状态机单例"""
    global _state_machine
    if _state_machine is None:
        _state_machine = TruthSeekerStateMachine(session_id=session_id, **kwargs)
    return _state_machine


def reset_state_machine():
    """重置状态机"""
    global _state_machine
    _state_machine = None
