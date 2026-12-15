"""mock 搜索后端：固定数据集，CI 离线可跑。"""

from typing import List

from truthseeker_tools.tools.search import SearchResult

# 固定数据集：覆盖中英文与常见事实性问题
MOCK_DATASET: dict[str, List[SearchResult]] = {
    "python": [
        {
            "title": "Python 官方网站",
            "url": "https://www.python.org/",
            "snippet": "Python 是一种解释型、面向对象、动态数据类型的高级程序设计语言。",
            "source_type": "mock",
        },
        {
            "title": "Python - Wikipedia",
            "url": "https://en.wikipedia.org/wiki/Python_(programming_language)",
            "snippet": "Python is a high-level, general-purpose programming language.",
            "source_type": "mock",
        },
    ],
    "mcp": [
        {
            "title": "Model Context Protocol",
            "url": "https://modelcontextprotocol.io/",
            "snippet": "MCP 是一个开放协议，标准化了应用程序向大语言模型提供上下文的方式。",
            "source_type": "mock",
        },
    ],
    "truthseeker": [
        {
            "title": "TruthSeeker 项目",
            "url": "https://example.com/truthseeker",
            "snippet": "TruthSeeker 是一个多模型辩论与事实核查系统。",
            "source_type": "mock",
        },
    ],
}

DEFAULT_RESULTS: List[SearchResult] = [
    {
        "title": "Mock 搜索结果",
        "url": "https://example.com/search",
        "snippet": "这是 mock 后端的默认结果，用于离线测试。",
        "source_type": "mock",
    }
]


class MockBackend:
    """按查询词关键字匹配固定数据集；无匹配时返回默认结果。"""

    name = "mock"

    def search(self, query: str, top_k: int = 5) -> List[SearchResult]:
        q = query.lower()
        results: List[SearchResult] = []
        for keyword, entries in MOCK_DATASET.items():
            if keyword in q:
                results.extend(entries)
        if not results:
            results = list(DEFAULT_RESULTS)
        return results[:top_k]
