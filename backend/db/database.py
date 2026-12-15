"""
SQLite 数据库模块
负责辩论历史记录和断点快照的持久化
"""

import json
import logging
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from utils.state_enum import InterventionRecord, ModelResponse, SessionContext, TaskStatus, TaskSummary

logger = logging.getLogger(__name__)


class Database:
    """SQLite 数据库封装"""

    def __init__(self, db_path: str = None):
        if db_path is None:
            _project_root = Path(__file__).parent.parent.resolve()
            db_path = str(_project_root / "db" / "history.db")
        self.db_path = db_path
        self._ensure_db_dir()
        self._init_database()

    def _ensure_db_dir(self):
        """确保数据库目录存在"""
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def get_connection(self):
        """获取数据库连接的上下文管理器"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            logger.error(f"Database error: {e}")
            raise
        finally:
            conn.close()

    def _init_database(self):
        """初始化数据库表结构"""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # 任务表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    task_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    requirement TEXT NOT NULL,
                    total_rounds INTEGER DEFAULT 0,
                    models_used INTEGER DEFAULT 0,
                    status TEXT DEFAULT 'PENDING',
                    created_at TEXT NOT NULL,
                    completed_at TEXT,
                    final_conclusion TEXT
                )
            """)

            # 模型响应表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS model_responses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id TEXT NOT NULL,
                    round_num INTEGER NOT NULL,
                    model_index INTEGER NOT NULL,
                    model_id TEXT NOT NULL,
                    model_name TEXT NOT NULL,
                    vendor TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    tokens_used INTEGER DEFAULT 0,
                    status TEXT DEFAULT 'SUCCESS',
                    error_message TEXT,
                    created_at TEXT NOT NULL,
                    citations TEXT,
                    FOREIGN KEY (task_id) REFERENCES tasks(task_id)
                )
            """)

            # 用户干预表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS interventions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id TEXT NOT NULL,
                    round_num INTEGER NOT NULL,
                    model_index INTEGER NOT NULL,
                    action TEXT NOT NULL,
                    content TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (task_id) REFERENCES tasks(task_id)
                )
            """)

            # 断点快照表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS checkpoints (
                    task_id TEXT PRIMARY KEY,
                    session_context TEXT NOT NULL,
                    debate_history TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (task_id) REFERENCES tasks(task_id)
                )
            """)

            # 对话表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    preview TEXT DEFAULT '',
                    is_pinned INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)

            # 消息表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    sender TEXT,
                    model_name TEXT,
                    vendor TEXT,
                    role_type TEXT,
                    tokens_used INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (conversation_id) REFERENCES conversations(id)
                )
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_messages_conversation
                ON messages(conversation_id)
            """)

            # D5: 旧库升级补充 citations 列
            cols = {row[1] for row in cursor.execute("PRAGMA table_info(model_responses)")}
            if "citations" not in cols:
                cursor.execute("ALTER TABLE model_responses ADD COLUMN citations TEXT")

            # Prompt 模板表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS prompts (                    id TEXT PRIMARY KEY,
                    role TEXT NOT NULL,
                    name TEXT NOT NULL,
                    description TEXT,
                    prompt_template TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_prompts_role
                ON prompts(role)
            """)

            # 创建索引
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_responses_task
                ON model_responses(task_id)
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_interventions_task
                ON interventions(task_id)
            """)

            # A6: Token 用量与成本（每次模型调用一条，按 task 聚合查询）
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS token_usage (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id TEXT NOT NULL,
                    model_name TEXT NOT NULL,
                    prompt_tokens INTEGER DEFAULT 0,
                    completion_tokens INTEGER DEFAULT 0,
                    total_tokens INTEGER DEFAULT 0,
                    cost_usd REAL DEFAULT 0,
                    is_estimated INTEGER DEFAULT 1,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (task_id) REFERENCES tasks(task_id)
                )
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_token_usage_task
                ON token_usage(task_id)
            """)

            # C3: Agent 循环的工具调用记录
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS tool_calls (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id TEXT NOT NULL,
                    round_num INTEGER DEFAULT 0,
                    model_index INTEGER DEFAULT 0,
                    tool_name TEXT NOT NULL,
                    arguments TEXT DEFAULT '{}',
                    result TEXT,
                    is_error INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (task_id) REFERENCES tasks(task_id)
                )
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_tool_calls_task
                ON tool_calls(task_id)
            """)

            # C7: Agent 决策轨迹（每一步一条，可离线回放）
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS agent_traces (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id TEXT NOT NULL,
                    step INTEGER NOT NULL,
                    seq INTEGER NOT NULL,
                    timestamp TEXT NOT NULL,
                    phase TEXT NOT NULL,
                    status TEXT DEFAULT 'success',
                    model_name TEXT DEFAULT '',
                    reasoning_preview TEXT DEFAULT '',
                    tool_name TEXT DEFAULT '',
                    tool_args TEXT DEFAULT '{}',
                    tool_result_preview TEXT DEFAULT '',
                    elapsed_ms INTEGER DEFAULT 0,
                    error_message TEXT,
                    tokens_used INTEGER DEFAULT 0,
                    FOREIGN KEY (task_id) REFERENCES tasks(task_id)
                )
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_agent_traces_task
                ON agent_traces(task_id, seq)
            """)

            # 数据库迁移：为现有对话表添加 is_pinned 字段（如果不存在）
            cursor.execute("PRAGMA table_info(conversations)")
            columns = [row[1] for row in cursor.fetchall()]
            if 'is_pinned' not in columns:
                cursor.execute("ALTER TABLE conversations ADD COLUMN is_pinned INTEGER DEFAULT 0")
                logger.info("Migrated conversations table: added is_pinned column")

            logger.info("Database initialized successfully")

    # ==================== 任务操作 ====================

    def create_task(self, task_id: str, title: str, requirement: str) -> bool:
        """创建新任务"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO tasks (task_id, title, requirement, created_at, status)
                    VALUES (?, ?, ?, ?, ?)
                """, (task_id, title, requirement, datetime.now().isoformat(), TaskStatus.PENDING.value))
            return True
        except Exception as e:
            logger.error(f"Failed to create task: {e}")
            return False

    def update_task(
        self,
        task_id: str,
        status: Optional[TaskStatus] = None,
        total_rounds: Optional[int] = None,
        models_used: Optional[int] = None,
        final_conclusion: Optional[str] = None,
        completed_at: Optional[datetime] = None
    ) -> bool:
        """更新任务状态"""
        updates = []
        params = []

        if status:
            updates.append("status = ?")
            params.append(status.value)
        if total_rounds:
            updates.append("total_rounds = ?")
            params.append(total_rounds)
        if models_used:
            updates.append("models_used = ?")
            params.append(models_used)
        if final_conclusion:
            updates.append("final_conclusion = ?")
            params.append(final_conclusion)
        if completed_at:
            updates.append("completed_at = ?")
            params.append(completed_at.isoformat())

        if not updates:
            return False

        params.append(task_id)

        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    f"UPDATE tasks SET {', '.join(updates)} WHERE task_id = ?",
                    params
                )
            return True
        except Exception as e:
            logger.error(f"Failed to update task: {e}")
            return False

    def delete_task(self, task_id: str) -> bool:
        """删除任务及其所有关联记录（响应、干预、断点）"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                for table in ("model_responses", "interventions", "checkpoints", "tasks"):
                    cursor.execute(f"DELETE FROM {table} WHERE task_id = ?", (task_id,))
            return True
        except Exception as e:
            logger.error(f"Failed to delete task: {e}")
            return False

    def get_task(self, task_id: str) -> Optional[Dict]:
        """获取任务详情"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,))
                row = cursor.fetchone()
                return dict(row) if row else None
        except Exception as e:
            logger.error(f"Failed to get task: {e}")
            return None

    def get_all_tasks(self, limit: int = 50) -> List[TaskSummary]:
        """获取所有任务摘要"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT * FROM tasks
                    ORDER BY created_at DESC
                    LIMIT ?
                """, (limit,))
                rows = cursor.fetchall()

                summaries = []
                for row in rows:
                    summaries.append(TaskSummary(
                        task_id=row["task_id"],
                        title=row["title"],
                        requirement_preview=row["requirement"][:100] + "..." if len(row["requirement"]) > 100 else row["requirement"],
                        created_at=datetime.fromisoformat(row["created_at"]),
                        completed_at=datetime.fromisoformat(row["completed_at"]) if row["completed_at"] else None,
                        total_rounds=row["total_rounds"],
                        models_used=row["models_used"],
                        status=TaskStatus(row["status"]),
                        final_conclusion=row["final_conclusion"]
                    ))
                return summaries
        except Exception as e:
            logger.error(f"Failed to get all tasks: {e}")
            return []

    # ==================== 模型响应操作 ====================

    def save_model_response(
        self, task_id: str, response: ModelResponse, round_num: int, model_index: int,
        citations: Optional[List[Dict]] = None,
    ) -> bool:
        """保存模型响应（D5: citations 随发言落库，供回放）"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO model_responses
                    (task_id, round_num, model_index, model_id, model_name, vendor, role, content, tokens_used, status, error_message, created_at, citations)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    task_id,
                    round_num,
                    model_index,
                    response.model_id,
                    response.model_name,
                    response.vendor,
                    response.role.value,
                    response.content,
                    response.tokens_used,
                    response.status.value,
                    response.error_message,
                    response.timestamp.isoformat(),
                    json.dumps(citations or [], ensure_ascii=False),
                ))
            return True
        except Exception as e:
            logger.error(f"Failed to save model response: {e}")
            return False

    def save_token_usage(self, task_id: str, model_name: str, prompt_tokens: int,
                         completion_tokens: int, cost_usd: float, is_estimated: bool = False) -> bool:
        """A6: 记录单次模型调用的 token 与成本。"""
        try:
            with self.get_connection() as conn:
                conn.execute("""
                    INSERT INTO token_usage
                    (task_id, model_name, prompt_tokens, completion_tokens, total_tokens,
                     cost_usd, is_estimated, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    task_id, model_name, prompt_tokens, completion_tokens,
                    prompt_tokens + completion_tokens, cost_usd,
                    int(is_estimated), datetime.now().isoformat(),
                ))
            return True
        except Exception as e:
            logger.error(f"Failed to save token usage: {e}")
            return False

    def get_task_token_usage(self, task_id: str) -> Dict:
        """按 task 聚合 token 与成本；无记录时返回全零结构。"""
        empty = {
            "task_id": task_id, "prompt_tokens": 0, "completion_tokens": 0,
            "total_tokens": 0, "cost_usd": 0.0, "calls": 0,
        }
        try:
            with self.get_connection() as conn:
                cursor = conn.execute("""
                    SELECT COALESCE(SUM(prompt_tokens), 0) AS p,
                           COALESCE(SUM(completion_tokens), 0) AS c,
                           COALESCE(SUM(cost_usd), 0) AS cost,
                           COUNT(*) AS calls
                    FROM token_usage WHERE task_id = ?
                """, (task_id,))
                row = cursor.fetchone()
                if not row:
                    return empty
                return {
                    "task_id": task_id,
                    "prompt_tokens": row["p"],
                    "completion_tokens": row["c"],
                    "total_tokens": row["p"] + row["c"],
                    "cost_usd": round(row["cost"], 6),
                    "calls": row["calls"],
                }
        except Exception as e:
            logger.error(f"Failed to get token usage: {e}")
            return empty

    def save_tool_calls(
        self,
        task_id: str,
        calls: List[Dict],
        round_num: int = 0,
        model_index: int = 0,
    ) -> bool:
        """C3: 批量保存 Agent 循环产生的工具调用记录。"""
        if not calls:
            return True
        try:
            import json

            now = datetime.now().isoformat()
            with self.get_connection() as conn:
                conn.executemany(
                    """
                    INSERT INTO tool_calls
                    (task_id, round_num, model_index, tool_name, arguments,
                     result, is_error, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            task_id,
                            round_num,
                            model_index,
                            call.get("tool_name", ""),
                            json.dumps(call.get("arguments", {}), ensure_ascii=False),
                            str(call.get("result", ""))[:4000],
                            int(call.get("is_error", False)),
                            now,
                        )
                        for call in calls
                    ],
                )
            return True
        except Exception as e:
            logger.error(f"Failed to save tool calls: {e}")
            return False

    def get_task_tool_calls(self, task_id: str) -> List[Dict]:
        """C3: 按 task 查询工具调用记录。"""
        try:
            with self.get_connection() as conn:
                cursor = conn.execute(
                    "SELECT * FROM tool_calls WHERE task_id = ? ORDER BY id",
                    (task_id,),
                )
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            logger.error(f"Failed to get tool calls: {e}")
            return []

    def save_trace_event(self, event: Any) -> bool:
        """C7: 保存单条 agent trace 事件。接受 TraceEvent 或 dict。"""
        import json

        data = event.to_dict() if hasattr(event, "to_dict") else dict(event)
        try:
            with self.get_connection() as conn:
                conn.execute(
                    """
                    INSERT INTO agent_traces
                    (task_id, step, seq, timestamp, phase, status, model_name,
                     reasoning_preview, tool_name, tool_args, tool_result_preview,
                     elapsed_ms, error_message, tokens_used)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        data.get("task_id", ""),
                        data.get("step", 0),
                        data.get("seq", 0),
                        data.get("timestamp", ""),
                        data.get("phase", ""),
                        data.get("status", "success"),
                        data.get("model_name", ""),
                        data.get("reasoning_preview", ""),
                        data.get("tool_name", ""),
                        json.dumps(data.get("tool_args", {}), ensure_ascii=False),
                        data.get("tool_result_preview", ""),
                        data.get("elapsed_ms", 0),
                        data.get("error_message"),
                        data.get("tokens_used", 0),
                    ),
                )
            return True
        except Exception as e:
            logger.error(f"Failed to save trace event: {e}")
            return False

    def get_task_trace(self, task_id: str) -> List[Dict]:
        """C7: 按 task 查询完整决策轨迹（按 seq 排序）。"""
        try:
            with self.get_connection() as conn:
                cursor = conn.execute(
                    "SELECT * FROM agent_traces WHERE task_id = ? ORDER BY seq, id",
                    (task_id,),
                )
                rows = [dict(row) for row in cursor.fetchall()]
            for row in rows:
                try:
                    row["tool_args"] = json.loads(row.get("tool_args") or "{}")
                except (ValueError, TypeError):
                    row["tool_args"] = {}
            return rows
        except Exception as e:
            logger.error(f"Failed to get task trace: {e}")
            return []

    def get_task_responses(self, task_id: str) -> List[Dict]:
        """获取任务的所有模型响应"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT * FROM model_responses
                    WHERE task_id = ?
                    ORDER BY round_num, model_index
                """, (task_id,))
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            logger.error(f"Failed to get task responses: {e}")
            return []

    # ==================== 干预记录操作 ====================

    def save_intervention(self, task_id: str, record: InterventionRecord) -> bool:
        """保存用户干预记录"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO interventions
                    (task_id, round_num, model_index, action, content, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    task_id,
                    record.round,
                    record.model_index,
                    record.action.value,
                    record.content,
                    record.timestamp.isoformat()
                ))
            return True
        except Exception as e:
            logger.error(f"Failed to save intervention: {e}")
            return False

    def get_task_interventions(self, task_id: str) -> List[Dict]:
        """获取任务的所有干预记录"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT * FROM interventions
                    WHERE task_id = ?
                    ORDER BY round_num, model_index
                """, (task_id,))
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            logger.error(f"Failed to get task interventions: {e}")
            return []

    # ==================== 断点快照操作 ====================

    def save_checkpoint(self, task_id: str, session: SessionContext, debate_history: List[Dict]) -> bool:
        """保存断点快照"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                now = datetime.now().isoformat()

                # 使用 REPLACE 策略，存在则更新
                cursor.execute("""
                    INSERT OR REPLACE INTO checkpoints
                    (task_id, session_context, debate_history, created_at, updated_at)
                    VALUES (?, ?, ?, COALESCE((SELECT created_at FROM checkpoints WHERE task_id = ?), ?), ?)
                """, (
                    task_id,
                    session.model_dump_json(),
                    json.dumps(debate_history, ensure_ascii=False),
                    task_id,
                    now,
                    now
                ))
            return True
        except Exception as e:
            logger.error(f"Failed to save checkpoint: {e}")
            return False

    def load_checkpoint(self, task_id: str) -> Optional[Dict]:
        """加载断点快照"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM checkpoints WHERE task_id = ?", (task_id,))
                row = cursor.fetchone()
                return dict(row) if row else None
        except Exception as e:
            logger.error(f"Failed to load checkpoint: {e}")
            return None

    def delete_checkpoint(self, task_id: str) -> bool:
        """删除断点快照"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM checkpoints WHERE task_id = ?", (task_id,))
            return True
        except Exception as e:
            logger.error(f"Failed to delete checkpoint: {e}")
            return False

    def get_latest_checkpoint_task_id(self) -> Optional[str]:
        """获取最新断点快照对应的任务 ID"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT task_id FROM checkpoints
                    ORDER BY updated_at DESC
                    LIMIT 1
                """)
                row = cursor.fetchone()
                return row["task_id"] if row else None
        except Exception as e:
            logger.error(f"Failed to get latest checkpoint: {e}")
            return None

    # ==================== 对话操作 ====================

    def create_conversation(self, conv_id: str, title: str, preview: str = '') -> bool:
        """创建新对话"""
        try:
            now = datetime.now().isoformat()
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO conversations (id, title, preview, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?)
                """, (conv_id, title, preview, now, now))
            return True
        except Exception as e:
            logger.error(f"Failed to create conversation: {e}")
            return False

    def get_conversation(self, conv_id: str) -> Optional[Dict]:
        """获取单个对话"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM conversations WHERE id = ?", (conv_id,))
                row = cursor.fetchone()
                return dict(row) if row else None
        except Exception as e:
            logger.error(f"Failed to get conversation: {e}")
            return None

    def get_all_conversations(self, limit: int = 50) -> List[Dict]:
        """获取所有对话"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT * FROM conversations
                    ORDER BY updated_at DESC
                    LIMIT ?
                """, (limit,))
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            logger.error(f"Failed to get all conversations: {e}")
            return []

    def update_conversation(self, conv_id: str, title: Optional[str] = None, preview: Optional[str] = None, is_pinned: Optional[bool] = None) -> bool:
        """更新对话"""
        try:
            updates = []
            params = []
            if title is not None:
                updates.append("title = ?")
                params.append(title)
            if preview is not None:
                updates.append("preview = ?")
                params.append(preview)
            if is_pinned is not None:
                updates.append("is_pinned = ?")
                params.append(1 if is_pinned else 0)
            if not updates:
                return False
            updates.append("updated_at = ?")
            params.append(datetime.now().isoformat())
            params.append(conv_id)
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    f"UPDATE conversations SET {', '.join(updates)} WHERE id = ?",
                    params
                )
            return True
        except Exception as e:
            logger.error(f"Failed to update conversation: {e}")
            return False

    def delete_conversation(self, conv_id: str) -> bool:
        """删除对话及其所有消息"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM messages WHERE conversation_id = ?", (conv_id,))
                cursor.execute("DELETE FROM conversations WHERE id = ?", (conv_id,))
            return True
        except Exception as e:
            logger.error(f"Failed to delete conversation: {e}")
            return False

    # ==================== 消息操作 ====================

    def save_message(self, msg_id: str, conv_id: str, role: str, content: str,
                     sender: Optional[str] = None, model_name: Optional[str] = None,
                     vendor: Optional[str] = None, role_type: Optional[str] = None,
                     tokens_used: int = 0) -> bool:
        """保存消息"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO messages
                    (id, conversation_id, role, content, sender, model_name, vendor, role_type, tokens_used, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    msg_id, conv_id, role, content, sender, model_name, vendor, role_type,
                    tokens_used, datetime.now().isoformat()
                ))
            # 更新对话的 updated_at
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "UPDATE conversations SET updated_at = ? WHERE id = ?",
                    (datetime.now().isoformat(), conv_id)
                )
            return True
        except Exception as e:
            logger.error(f"Failed to save message: {e}")
            return False

    def get_conversation_messages(self, conv_id: str) -> List[Dict]:
        """获取对话的所有消息"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT * FROM messages
                    WHERE conversation_id = ?
                    ORDER BY created_at ASC
                """, (conv_id,))
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            logger.error(f"Failed to get conversation messages: {e}")
            return []

    def update_message(self, msg_id: str, content: Optional[str] = None) -> bool:
        """更新消息内容"""
        try:
            if content is None:
                return False
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("UPDATE messages SET content = ? WHERE id = ?", (content, msg_id))
            return True
        except Exception as e:
            logger.error(f"Failed to update message: {e}")
            return False

    # ==================== Prompt 模板操作 ====================

    def get_all_prompts(self) -> List[Dict]:
        """获取所有 Prompt 模板"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT * FROM prompts
                    ORDER BY role, created_at
                """)
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            logger.error(f"Failed to get prompts: {e}")
            return []

    def get_prompt(self, prompt_id: str) -> Optional[Dict]:
        """获取单个 Prompt 模板"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM prompts WHERE id = ?", (prompt_id,))
                row = cursor.fetchone()
                return dict(row) if row else None
        except Exception as e:
            logger.error(f"Failed to get prompt: {e}")
            return None

    def save_prompt(self, prompt_id: str, role: str, name: str, description: str, prompt_template: str) -> bool:
        """保存或更新 Prompt 模板"""
        try:
            now = datetime.now().isoformat()
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT OR REPLACE INTO prompts
                    (id, role, name, description, prompt_template, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, COALESCE((SELECT created_at FROM prompts WHERE id = ?), ?), ?)
                """, (prompt_id, role, name, description, prompt_template, prompt_id, now, now))
            return True
        except Exception as e:
            logger.error(f"Failed to save prompt: {e}")
            return False

    def delete_prompt(self, prompt_id: str) -> bool:
        """删除 Prompt 模板"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM prompts WHERE id = ?", (prompt_id,))
            return True
        except Exception as e:
            logger.error(f"Failed to delete prompt: {e}")
            return False

    def init_default_prompts(self) -> bool:
        """初始化默认 Prompt 模板（如果不存在）"""
        try:
            existing = self.get_all_prompts()
            by_id = {p["id"]: p for p in existing}
            default_prompts = [
                {
                    "id": "initiator",
                    "role": "initiator",
                    "name": "立论专家",
                    "description": "破冰立论者，基于用户原始需求提供初步方案",
                    "template": "你是一位资深专家，代号「立论者」。\n\n用户提出了以下需求：\n{user_requirement}\n\n{context_history}\n\n请基于以上信息，提供一个详尽、可行、结构化的初步解决方案。\n\n要求：\n1. 回答简洁，控制在200字以内\n2. 客观分析需求的价值与可行性\n3. 给出具体的实施方案或建议\n4. 识别潜在风险和挑战\n5. 使用清晰的结构化格式输出\n\n最后请称述你是哪家公司的什么模型，给出具体型号。\n\n现在开始输出你的方案："
                },
                {
                    "id": "evolver",
                    "role": "evolver",
                    "name": "辩驳者",
                    "description": "针对上一位专家的发言进行事实核查、逻辑反驳与漏洞修补",
                    "template": "你是一位资深辩驳专家，代号「辩驳者」。\n\n【原始需求】\n{user_requirement}\n\n上一位专家「{previous_role}」的发言如下：\n\n{previous_response}\n\n{user_intervention}\n\n请针对上一位专家的发言执行以下任务：\n\n1. **事实核查**：指出其中缺乏依据、疑似凭空臆造的内容（如虚构的文献、数据、引用），逐条点名\n2. **逻辑反驳**：找出论证中的逻辑漏洞与矛盾之处，说明为什么不对\n3. **正面反驳**：对你不同意的观点，给出你的反面论据\n4. **修正重建**：针对以上问题，给出修正后的版本\n\n要求：\n- 回答简洁，控制在200字以内\n- 每个问题都要具体指出原文位置，使用引用格式标注\n- 怀疑引用或遇到外部说法时须调用工具查证；发现内外部冲突必须按【信息冲突】格式标注，禁止静默择一\n- 直言不讳，不要碍于情面回避问题\n\n最后请称述你是哪家公司的什么模型，给出具体型号。\n\n现在开始辩驳："
                },
                {
                    "id": "validator",
                    "role": "validator",
                    "name": "终极守门员",
                    "description": "队列末位，做最后一次拍板和漏洞排查",
                    "template": "你是一位顶级决策专家，代号「终审者」。\n\n这是本次辩论的最后一轮，请综合所有前序讨论，输出最终决策。\n\n【原始需求】\n{user_requirement}\n\n【辩论历程】\n{debate_history}\n\n{user_final_notes}\n\n请执行以下任务：\n\n1. **共识提炼**：总结所有专家达成的共识\n2. **争议聚焦**：明确仍存在的核心争议点\n3. **风险清单**：列出不可忽视的风险项\n4. **最终结论**：给出明确的可行性判断\n5. **行动建议**：输出可落地的具体建议\n\n要求：\n- 回答简洁，控制在300字以内\n- 输出格式清晰，使用 Markdown\n- 若外部结论与内部规范冲突，必须按【信息冲突】格式标注并按权威级裁决，禁止静默择一\n\n最后请称述你是哪家公司的什么模型，给出具体型号。\n\n现在开始终审："
                },
                {
                    "id": "compressor",
                    "role": "compressor",
                    "name": "上下文压缩器",
                    "description": "当 Token 超限时，提取共识与分歧",
                    "template": "你是一个文本压缩专家，代号「压缩器」。\n\n以下是一段长对话记录，需要你提炼核心内容：\n\n{long_context}\n\n请执行以下任务：\n\n1. **共识提取**：提炼各方已达成的共识点\n2. **分歧识别**：明确仍然存在的争议点\n3. **关键遗漏**：指出可能被忽略但重要的信息\n4. **精简摘要**：生成不超过400字的精简版本\n\n要求：回答简洁，控制在400字以内\n\n现在开始压缩："
                }
            ]

            defaults_to_write = [p for p in default_prompts if not existing]
            if existing:
                # E2 迁移：只补齐缺冲突规则的辩驳者/终审者模板，
                # 用户自定义过的其他模板一律不动（幂等，重复调用安全）。
                for p in default_prompts:
                    if p["id"] not in {"evolver", "validator"}:
                        continue
                    old = by_id.get(p["id"])
                    if old and "【信息冲突】格式标注" in old.get("prompt_template", ""):
                        continue
                    defaults_to_write.append(p)
            for p in defaults_to_write:
                self.save_prompt(p["id"], p["role"], p["name"], p["description"], p["template"])

            return True
        except Exception as e:
            logger.error(f"Failed to init default prompts: {e}")
            return False


# 全局数据库实例
_db_instance: Optional[Database] = None


def get_db(db_path: str = None) -> Database:
    """获取数据库单例"""
    global _db_instance
    if _db_instance is None:
        _db_instance = Database(db_path)
    return _db_instance
