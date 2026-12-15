"""搜索后端注册表：按配置名选择实现。"""

from typing import List

from truthseeker_tools.tools.backends.mock import MockBackend
from truthseeker_tools.tools.backends.tavily import TavilyBackend
from truthseeker_tools.tools.backends.wikipedia import WikipediaBackend
from truthseeker_tools.tools.search import SearchError, SearchResult

# C6: 工具声明（权限级别 + 参数白名单 schema），供后端注册时读取
TOOL_DECLARATIONS: dict[str, dict] = {
    "ping": {
        "permission": "read_only",
        "param_schema": {
            "type": "object",
            "properties": {"message": {"type": "string"}},
            "required": ["message"],
        },
    },
    "web_search": {
        "permission": "read_only",
        "param_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "minLength": 1, "maxLength": 500},
                "top_k": {"type": "integer", "minimum": 1, "maximum": 50},
            },
            "required": ["query"],
        },
    },
}


class SearchRegistry:
    """按 backend 名分发搜索请求。"""

    def __init__(self, backend: str = "mock", **kwargs) -> None:
        self.backend_name = backend.lower()
        self._instance = self._create(self.backend_name, **kwargs)

    @staticmethod
    def _create(name: str, **kwargs) -> object:
        if name == "mock":
            return MockBackend()
        if name == "wikipedia":
            return WikipediaBackend(**kwargs)
        if name == "tavily":
            return TavilyBackend(**kwargs)
        raise SearchError(
            f"Unknown search backend: {name!r}. Choose from: mock, wikipedia, tavily"
        )

    def search(self, query: str, top_k: int = 5) -> List[SearchResult]:
        return self._instance.search(query, top_k)  # type: ignore[attr-defined]


def create_search_registry(backend: str | None = None, **kwargs) -> SearchRegistry:
    """工厂：未指定时从环境变量 SEARCH_BACKEND 读取，默认 mock。"""
    import os

    return SearchRegistry(backend or os.environ.get("SEARCH_BACKEND", "mock"), **kwargs)
