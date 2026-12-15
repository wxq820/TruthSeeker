"""
Agent 决策轨迹记录（C7）。

每次 agent 循环的每一步都被记录，可查询、可回放。
这是"生产级"与"demo"的区别：能回答"agent 当时在想什么"。

TraceEvent 结构同时作为前端 C8 面板的数据源（共用字段）。
"""

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional

from core.tokens import estimate_tokens

# phase 常量
PHASE_MODEL_CALL = "model_call"
PHASE_TOOL_CALL = "tool_call"
PHASE_TOOL_RESULT = "tool_result"
PHASE_FINALIZE = "finalize"

# status 常量
STATUS_SUCCESS = "success"
STATUS_ERROR = "error"
STATUS_TIMEOUT = "timeout"
STATUS_SKIPPED = "skipped"


@dataclass
class TraceEvent:
    """一步决策轨迹。"""

    task_id: str
    step: int
    timestamp: str
    phase: str
    status: str = STATUS_SUCCESS
    model_name: str = ""
    reasoning_preview: str = ""
    tool_name: str = ""
    tool_args: Dict[str, Any] = field(default_factory=dict)
    tool_result_preview: str = ""
    elapsed_ms: int = 0
    error_message: Optional[str] = None
    tokens_used: int = 0
    seq: int = 0  # 同一步内的事件序号，保证回放顺序

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TraceEvent":
        fields = set(cls.__dataclass_fields__)
        return cls(**{k: v for k, v in data.items() if k in fields})


# sink: 每写一条事件就调用（落库 / WebSocket 推送）
TraceSink = Callable[[TraceEvent], None]


class TraceRecorder:
    """轨迹记录器：内存缓冲 + 可注入 sink。

    不直接依赖数据库或 WebSocket，避免循环 import；由上层注入 sink 完成落库/推送。
    """

    def __init__(
        self,
        task_id: str,
        model_name: str = "",
        sinks: Optional[List[TraceSink]] = None,
    ) -> None:
        self.task_id = task_id
        self.model_name = model_name
        self.sinks = sinks or []
        self.events: List[TraceEvent] = []
        self._seq = 0

    def add(self, phase: str, **kwargs: Any) -> TraceEvent:
        """记录一步事件。kwargs 覆盖 TraceEvent 的可选字段。"""
        self._seq += 1
        event = TraceEvent(
            task_id=self.task_id,
            step=int(kwargs.pop("step", 0)),
            timestamp=kwargs.pop("timestamp", datetime.now().isoformat()),
            phase=phase,
            model_name=kwargs.pop("model_name", self.model_name),
            seq=self._seq,
            **kwargs,
        )
        self.events.append(event)
        for sink in self.sinks:
            try:
                sink(event)
            except Exception:  # noqa: BLE001 - trace 失败不能影响 agent 循环
                pass
        return event

    def add_model_call(
        self,
        step: int,
        messages: List[Dict[str, Any]],
        reply_text: str,
        elapsed_ms: int,
        error: Optional[str] = None,
    ) -> TraceEvent:
        """记录模型调用：推理摘要 + token 数 + 耗时 + 状态。"""
        preview = (reply_text or "")[:200]
        return self.add(
            PHASE_MODEL_CALL,
            step=step,
            reasoning_preview=preview,
            elapsed_ms=elapsed_ms,
            tokens_used=estimate_tokens(preview) + estimate_tokens(
                str(messages[-1].get("content", "")) if messages else ""
            ),
            status=STATUS_ERROR if error else STATUS_SUCCESS,
            error_message=error,
        )

    def add_tool_call(
        self,
        step: int,
        tool_name: str,
        tool_args: Dict[str, Any],
        status: str = STATUS_SUCCESS,
        error: Optional[str] = None,
    ) -> TraceEvent:
        return self.add(
            PHASE_TOOL_CALL,
            step=step,
            tool_name=tool_name,
            tool_args=tool_args,
            status=status,
            error_message=error,
        )

    def add_tool_result(
        self,
        step: int,
        tool_name: str,
        result: Any,
        elapsed_ms: int,
        status: str = STATUS_SUCCESS,
        error: Optional[str] = None,
    ) -> TraceEvent:
        preview = str(result)[:200] if result is not None else ""
        if error:
            preview = error[:200]
        return self.add(
            PHASE_TOOL_RESULT,
            step=step,
            tool_name=tool_name,
            tool_result_preview=preview,
            elapsed_ms=elapsed_ms,
            status=status,
            error_message=error,
        )

    def add_finalize(
        self,
        step: int,
        text: str,
        termination: str,
        elapsed_ms: int = 0,
    ) -> TraceEvent:
        return self.add(
            PHASE_FINALIZE,
            step=step,
            reasoning_preview=text[:200],
            elapsed_ms=elapsed_ms,
            status=STATUS_SUCCESS,
            error_message=None if termination != "model_error" else "model error",
        )

    def to_list(self) -> List[Dict[str, Any]]:
        """给 API/前端的结构（按 seq 排序）。"""
        return [e.to_dict() for e in sorted(self.events, key=lambda e: e.seq)]


def replay_trace(events: List[Dict[str, Any]]) -> str:
    """按 trace 重现决策路径的可读文本（离线回放脚本也用它）。"""
    lines = []
    for e in sorted(events, key=lambda x: x.get("seq", 0)):
        phase = e.get("phase", "?")
        step = e.get("step", 0)
        if phase == PHASE_MODEL_CALL:
            lines.append(
                f"[step {step}] 模型调用 ({e.get('model_name', '')}) "
                f"→ {e.get('reasoning_preview', '')[:60]!r} "
                f"({e.get('elapsed_ms', 0)}ms, {e.get('status', '')})"
            )
        elif phase == PHASE_TOOL_CALL:
            lines.append(
                f"[step {step}] 工具调用 {e.get('tool_name', '')} "
                f"args={json.dumps(e.get('tool_args', {}), ensure_ascii=False)[:80]}"
            )
        elif phase == PHASE_TOOL_RESULT:
            status = e.get("status", "")
            detail = e.get("error_message") or e.get("tool_result_preview", "")
            lines.append(
                f"[step {step}] 工具结果 {e.get('tool_name', '')} "
                f"[{status}] {str(detail)[:80]!r} ({e.get('elapsed_ms', 0)}ms)"
            )
        elif phase == PHASE_FINALIZE:
            lines.append(
                f"[step {step}] 收敛 → {e.get('reasoning_preview', '')[:80]!r}"
            )
        else:
            lines.append(f"[step {step}] {phase}")
    return "\n".join(lines)
