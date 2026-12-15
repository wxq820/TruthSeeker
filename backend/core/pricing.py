"""按模型族/名称计价的可配置价格表。

价格单位：USD / 1M tokens（输入、输出分别计价）。
配置文件：config/pricing.json；缺失时回退到内置默认值。
"""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PRICING_PATH = _PROJECT_ROOT / "config" / "pricing.json"

# 保守默认值（2026-12 量级，用于离线估算；真实账单以 provider 为准）
_DEFAULT_PRICING: dict = {
    "default": {"input_per_million": 0.5, "output_per_million": 1.5},
    "models": {
        "gpt-4o": {"input_per_million": 2.5, "output_per_million": 10.0},
        "gpt-4o-mini": {"input_per_million": 0.15, "output_per_million": 0.6},
        "claude-sonnet-4-20250514": {"input_per_million": 3.0, "output_per_million": 15.0},
        "deepseek-chat": {"input_per_million": 0.27, "output_per_million": 1.1},
        "qwen-plus": {"input_per_million": 0.4, "output_per_million": 1.2},
        "doubao-pro-32k": {"input_per_million": 0.8, "output_per_million": 2.0},
    },
}


@dataclass(frozen=True)
class Price:
    input_per_million: float
    output_per_million: float


class PricingTable:
    """从 JSON 加载的价格表，可按 model 名精确匹配或按 vendor 族匹配。"""

    def __init__(self, path: Optional[Path] = None):
        self.path = Path(path) if path else DEFAULT_PRICING_PATH
        self._data = self._load()

    def _load(self) -> dict:
        if self.path.exists():
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(data.get("default"), dict) and isinstance(data.get("models"), dict):
                    return data
            except (json.JSONDecodeError, OSError):
                pass
        return _DEFAULT_PRICING

    def get_price(self, model_name: str) -> Price:
        entry = self._data["models"].get(model_name, {})
        if not isinstance(entry, dict) or "input_per_million" not in entry:
            entry = self._data["default"]
        return Price(
            input_per_million=float(entry.get("input_per_million", 0)),
            output_per_million=float(entry.get("output_per_million", 0)),
        )


pricing_table = PricingTable()
