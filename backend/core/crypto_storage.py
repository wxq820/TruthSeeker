"""模型配置加密存储：只有密文落盘，明文仅存在于内存与请求/响应传输中。

威胁模型（详见 docs/SECURITY.md）：
- 防护：误把 data/ 加进 git、配置文件被拷走、磁盘上直接 grep 到 key；
- 不防护：本机已取得代码与密钥文件的攻击者（本机单机应用的固有边界）。

密钥文件 data/.secret.key 由本模块自动生成并放在 .gitignore 的 data/ 下，
删除它会导致已加密的配置无法解密——此时重置配置即可，不会泄漏任何 key。
"""

import json
import os
import stat
from pathlib import Path
from typing import Optional

from core.config import settings
from cryptography.fernet import Fernet, InvalidToken


class CryptoStorage:
    """JSON 文件的加密存储：字段值形如 ``enc:<fernet-token>``。"""

    def __init__(self, path: Optional[Path] = None, key_path: Optional[Path] = None):
        self.path = Path(path) if path else settings.MODELS_FILE
        self.key_path = Path(key_path) if key_path else settings.ENCRYPTION_KEY_PATH
        self._fernet = Fernet(self._load_or_create_key())

    def _load_or_create_key(self) -> bytes:
        if self.key_path.exists():
            key = self.key_path.read_bytes().strip()
        else:
            key = Fernet.generate_key()
            self.key_path.parent.mkdir(parents=True, exist_ok=True)
            self.key_path.write_bytes(key)
            try:
                self.key_path.chmod(stat.S_IRUSR | stat.S_IWUSR)
            except OSError:
                pass
        return key

    def encrypt(self, plaintext: str) -> str:
        return "enc:" + self._fernet.encrypt(plaintext.encode("utf-8")).decode("ascii")

    def decrypt(self, value: Optional[str]) -> Optional[str]:
        """解密；普通字符串原样返回（兼容历史配置），无法解密的密文返回 None。"""
        if not value:
            return value
        if not value.startswith("enc:"):
            return value
        try:
            return self._fernet.decrypt(value[4:].encode("ascii")).decode("utf-8")
        except (InvalidToken, ValueError, UnicodeDecodeError):
            return None

    def load(self) -> dict:
        if not self.path.exists():
            return {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}
        if not isinstance(data, dict):
            return {}
        return {str(k): v for k, v in data.items() if isinstance(v, dict)}

    def save(self, data: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        try:
            self.path.chmod(stat.S_IRUSR | stat.S_IWUSR)
        except OSError:
            pass

    @staticmethod
    def secret_fingerprint(value: Optional[str]) -> Optional[str]:
        """给前端展示用的非敏感指纹，不暴露 key 的任何可逆信息。"""
        if not value or value.startswith("enc:"):
            return None
        import hashlib

        return "sha256:" + hashlib.sha256(value.encode("utf-8")).hexdigest()[:12]


def resolve_api_key(record: dict, storage: CryptoStorage) -> str:
    """解析模型调用的 key：用户保存的加密 key 优先，其次环境变量。"""
    saved = storage.decrypt(record.get("api_key"))
    if saved:
        return saved

    vendor = str(record.get("vendor", "")).lower()
    key = {
        "openai": settings.OPENAI_API_KEY,
        "claude": settings.ANTHROPIC_API_KEY,
        "anthropic": settings.ANTHROPIC_API_KEY,
        "dashscope": settings.DASHSCOPE_API_KEY,
        "ali": settings.DASHSCOPE_API_KEY,
        "volcengine": settings.VOLCENGINE_API_KEY,
        "douyin": settings.VOLCENGINE_API_KEY,
    }.get(vendor)

    if key:
        return key

    # 自定义中转站：按环境变量名显式配置，如 CUSTOM_API_KEY / MY_RELAY_API_KEY。
    env_name = str(record.get("api_key_env", "") or "").strip()
    if env_name and env_name.isidentifier():
        return os.environ.get(env_name, "") or ""
    return ""
