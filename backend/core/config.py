"""统一配置入口：环境变量 > .env > 默认值。

A5 的密钥治理原则：
- 真实 key 只来自进程环境变量或本地未跟踪的 .env 文件；
- 被 git 跟踪的代码和 JSON 里不保存任何真实 key；
- 前端保存的 key 由调用方用 CryptoStorage 加密后落盘，CONFIG 不持有明文。
"""

import os
from pathlib import Path
from typing import Optional

try:
    from dotenv import load_dotenv
except ImportError:  # 未安装 python-dotenv 时仍可用进程环境变量
    load_dotenv = None

_PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings:
    """轻量配置对象：属性访问即读取环境变量（每次读都取当前值，便于测试隔离）。"""

    _ENV_PATH = _PROJECT_ROOT / ".env"

    def __init__(self):
        self.load_dotenv()

    @classmethod
    def load_dotenv(cls, override: bool = False) -> bool:
        """加载 .env。返回是否成功加载（文件不存在或依赖缺失均返回 False）。"""
        if load_dotenv is None:
            return False
        return bool(load_dotenv(cls._ENV_PATH, override=override))

    @staticmethod
    def _get(name: str, default: Optional[str] = None) -> Optional[str]:
        value = os.environ.get(name)
        if value is None or value == "":
            return default
        return value

    @staticmethod
    def _get_int(name: str, default: int) -> int:
        raw = Settings._get(name)
        if raw is None:
            return default
        try:
            return int(raw)
        except ValueError:
            return default

    @staticmethod
    def _get_bool(name: str, default: bool = False) -> bool:
        raw = Settings._get(name)
        if raw is None:
            return default
        return raw.strip().lower() in ("1", "true", "yes", "on")

    @property
    def OPENAI_API_KEY(self) -> Optional[str]:
        return self._get("OPENAI_API_KEY")

    @property
    def OPENAI_BASE_URL(self) -> str:
        return self._get("OPENAI_BASE_URL", "https://api.openai.com/v1")

    @property
    def ANTHROPIC_API_KEY(self) -> Optional[str]:
        return self._get("ANTHROPIC_API_KEY")

    @property
    def DASHSCOPE_API_KEY(self) -> Optional[str]:
        return self._get("DASHSCOPE_API_KEY")

    @property
    def VOLCENGINE_API_KEY(self) -> Optional[str]:
        return self._get("VOLCENGINE_API_KEY")

    @property
    def VOLCENGINE_BASE_URL(self) -> str:
        return self._get("VOLCENGINE_BASE_URL", "https://ark.cn-beijing.volces.com/api/v3")

    @property
    def TAVILY_API_KEY(self) -> Optional[str]:
        return self._get("TAVILY_API_KEY")

    @property
    def SEARCH_BACKEND(self) -> str:
        return self._get("SEARCH_BACKEND", "mock")

    @property
    def MAX_TOKEN_THRESHOLD(self) -> int:
        return self._get_int("MAX_TOKEN_THRESHOLD", 150000)

    @property
    def DEFAULT_ROUND(self) -> int:
        return self._get_int("DEFAULT_ROUND", 3)

    @property
    def DEBUG_MODE(self) -> bool:
        return self._get_bool("DEBUG_MODE", False)

    @property
    def USE_AGENT_LOOP(self) -> bool:
        """C3: 辩论主流程是否走 Agent 循环；false 时退回旧的直接调用。"""
        return self._get_bool("USE_AGENT_LOOP", True)

    @property
    def AGENT_MAX_STEPS(self) -> int:
        """C3/C4: Agent 循环最大步数，默认 8。"""
        return self._get_int("AGENT_MAX_STEPS", 8)

    @property
    def AGENT_TOKEN_BUDGET(self) -> int:
        """C4: 单次 Agent 循环的 token 预算；0 表示不限。"""
        return self._get_int("AGENT_TOKEN_BUDGET", 0)

    @property
    def AGENT_MAX_CONCURRENT_TOOLS(self) -> int:
        """C5: 单次响应内工具调用并发上限。"""
        return self._get_int("AGENT_MAX_CONCURRENT_TOOLS", 5)

    @property
    def DATA_DIR(self) -> Path:
        return Path(self._get("DATA_DIR", str(_PROJECT_ROOT / "data")))

    @property
    def ENCRYPTION_KEY_PATH(self) -> Path:
        return Path(self._get("ENCRYPTION_KEY_PATH", str(self.DATA_DIR / ".secret.key")))

    @property
    def MODELS_FILE(self) -> Path:
        return self.DATA_DIR / "models.json"


settings = Settings()
