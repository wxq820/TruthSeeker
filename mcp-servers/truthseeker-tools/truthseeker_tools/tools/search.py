"""统一搜索接口与返回结构。

所有后端（mock / wikipedia / tavily）返回同一结构：
    {"title": str, "url": str, "snippet": str, "source_type": str}

C2 的可插拔设计：SearchBackend 是协议（Protocol），registry 按配置选择实现。
"""

from typing import TypedDict


class SearchResult(TypedDict):
    """统一的搜索结果条目。"""

    title: str
    url: str
    snippet: str
    source_type: str


class SearchError(Exception):
    """搜索后端配置或调用失败（可安全展示给用户）。"""


# 默认超时（秒），各后端可覆盖
DEFAULT_TIMEOUT = 10
