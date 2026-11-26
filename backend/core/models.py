"""
TruthSeeker 领域模型定义
使用 dataclass 替代 dict，增强类型安全与代码可读性
"""

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

from utils.state_enum import InterventionAction, ModelStatus, RoleType, TaskStatus


@dataclass
class ModelSpec:
    """模型规格定义"""
    model_id: str
    model_name: str
    vendor: str  # e.g., "openai", "anthropic"
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    temperature: float = 0.7
    max_tokens: int = 2000

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典（用于序列化）"""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ModelSpec":
        """从字典构造"""
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class SpeechRecord:
    """模型发言记录"""
    model_id: str
    model_name: str
    role: RoleType  # initiator / evolver / validator
    round_number: int
    content: str
    tokens_used: int = 0
    status: ModelStatus = ModelStatus.SUCCESS
    error_message: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        d = asdict(self)
        d['role'] = self.role.value if isinstance(self.role, RoleType) else self.role
        d['status'] = self.status.value if isinstance(self.status, ModelStatus) else self.status
        d['timestamp'] = self.timestamp.isoformat()
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SpeechRecord":
        """从字典构造"""
        d = data.copy()
        if isinstance(d.get('role'), str):
            d['role'] = RoleType(d['role'])
        if isinstance(d.get('status'), str):
            d['status'] = ModelStatus(d['status'])
        if isinstance(d.get('timestamp'), str):
            d['timestamp'] = datetime.fromisoformat(d['timestamp'])
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


@dataclass
class InterventionInfo:
    """用户干预信息"""
    action: InterventionAction
    content: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'action': self.action.value if isinstance(self.action, InterventionAction) else self.action,
            'content': self.content,
            'timestamp': self.timestamp.isoformat()
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "InterventionInfo":
        """从字典构造"""
        d = data.copy()
        if isinstance(d.get('action'), str):
            d['action'] = InterventionAction(d['action'])
        if isinstance(d.get('timestamp'), str):
            d['timestamp'] = datetime.fromisoformat(d['timestamp'])
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


@dataclass
class ToolCallRecord:
    """工具调用记录（agent 循环产生）"""
    tool_name: str
    arguments: Dict[str, Any]
    result: Optional[str] = None
    is_error: bool = False
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        d = asdict(self)
        d['timestamp'] = self.timestamp.isoformat()
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ToolCallRecord":
        """从字典构造"""
        d = data.copy()
        if isinstance(d.get('timestamp'), str):
            d['timestamp'] = datetime.fromisoformat(d['timestamp'])
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


@dataclass
class DebateTask:
    """辩论任务领域对象"""
    task_id: str
    title: str
    requirement: str
    state: str  # 使用字符串，对应 AppState
    target_rounds: int
    model_ids: List[str] = field(default_factory=list)
    current_round: int = 0
    current_model_index: int = 0
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)

    # 收集数据
    speeches: List[SpeechRecord] = field(default_factory=list)
    interventions: List[InterventionInfo] = field(default_factory=list)
    tool_calls: List[ToolCallRecord] = field(default_factory=list)

    # 结果
    final_report: Optional[str] = None
    error_message: Optional[str] = None
    status: TaskStatus = TaskStatus.PENDING

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典（用于 WebSocket 序列化和数据库存储）"""
        return {
            'task_id': self.task_id,
            'title': self.title,
            'requirement': self.requirement,
            'state': self.state,
            'target_rounds': self.target_rounds,
            'model_ids': self.model_ids,
            'current_round': self.current_round,
            'current_model_index': self.current_model_index,
            'created_at': self.created_at.isoformat() if isinstance(self.created_at, datetime) else self.created_at,
            'updated_at': self.updated_at.isoformat() if isinstance(self.updated_at, datetime) else self.updated_at,
            'speeches': [s.to_dict() for s in self.speeches],
            'interventions': [i.to_dict() for i in self.interventions],
            'tool_calls': [tc.to_dict() for tc in self.tool_calls],
            'final_report': self.final_report,
            'error_message': self.error_message,
            'status': self.status.value if isinstance(self.status, TaskStatus) else self.status,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DebateTask":
        """从字典构造"""
        d = data.copy()

        # 反序列化嵌套对象
        if 'speeches' in d:
            d['speeches'] = [SpeechRecord.from_dict(s) if isinstance(s, dict) else s for s in d['speeches']]
        if 'interventions' in d:
            d['interventions'] = [InterventionInfo.from_dict(i) if isinstance(i, dict) else i for i in d['interventions']]
        if 'tool_calls' in d:
            d['tool_calls'] = [ToolCallRecord.from_dict(tc) if isinstance(tc, dict) else tc for tc in d['tool_calls']]

        # 时间戳处理
        if isinstance(d.get('created_at'), str):
            d['created_at'] = datetime.fromisoformat(d['created_at'])
        if isinstance(d.get('updated_at'), str):
            d['updated_at'] = datetime.fromisoformat(d['updated_at'])

        # 枚举处理
        if isinstance(d.get('status'), str):
            d['status'] = TaskStatus(d['status'])

        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})

    def add_speech(self, speech: SpeechRecord) -> None:
        """添加一条发言"""
        self.speeches.append(speech)
        self.updated_at = datetime.now()

    def add_intervention(self, intervention: InterventionInfo) -> None:
        """添加干预记录"""
        self.interventions.append(intervention)
        self.updated_at = datetime.now()

    def add_tool_call(self, tool_call: ToolCallRecord) -> None:
        """添加工具调用记录"""
        self.tool_calls.append(tool_call)
        self.updated_at = datetime.now()


@dataclass
class AgentTurn:
    """Agent 循环的一个回合"""
    turn_number: int
    agent_name: str
    task_id: str

    # 输入
    prompt: str
    context: str = ""

    # 执行状态
    status: str = "PENDING"  # PENDING / THINKING / EXECUTING / COMPLETED / ERROR
    tool_calls_planned: List[str] = field(default_factory=list)
    tool_calls_executed: List[ToolCallRecord] = field(default_factory=list)

    # 输出
    response: Optional[str] = None
    error_message: Optional[str] = None

    # 时间
    start_time: datetime = field(default_factory=datetime.now)
    end_time: Optional[datetime] = None
    tokens_used: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'turn_number': self.turn_number,
            'agent_name': self.agent_name,
            'task_id': self.task_id,
            'prompt': self.prompt,
            'context': self.context,
            'status': self.status,
            'tool_calls_planned': self.tool_calls_planned,
            'tool_calls_executed': [tc.to_dict() for tc in self.tool_calls_executed],
            'response': self.response,
            'error_message': self.error_message,
            'start_time': self.start_time.isoformat() if isinstance(self.start_time, datetime) else self.start_time,
            'end_time': self.end_time.isoformat() if isinstance(self.end_time, datetime) and self.end_time else None,
            'tokens_used': self.tokens_used,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AgentTurn":
        """从字典构造"""
        d = data.copy()

        if 'tool_calls_executed' in d:
            d['tool_calls_executed'] = [ToolCallRecord.from_dict(tc) if isinstance(tc, dict) else tc
                                       for tc in d['tool_calls_executed']]

        if isinstance(d.get('start_time'), str):
            d['start_time'] = datetime.fromisoformat(d['start_time'])
        if isinstance(d.get('end_time'), str):
            d['end_time'] = datetime.fromisoformat(d['end_time'])

        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})
