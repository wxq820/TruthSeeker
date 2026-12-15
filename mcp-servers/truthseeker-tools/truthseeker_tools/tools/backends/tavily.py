"""tavily 搜索后端：需要 TAVILY_API_KEY，缺 key 时报清晰错误而不是崩溃。"""

import os
from typing import Any, List

import httpx
from truthseeker_tools.tools.search import DEFAULT_TIMEOUT, SearchError, SearchResult

TAVILY_API_URL = "https://api.tavily.com/search"


class TavilyBackend:
    """调用 Tavily Search API；key 来自构造参数或 TAVILY_API_KEY 环境变量。"""

    name = "tavily"

    def __init__(
        self,
        api_key: str | None = None,
        timeout: int = DEFAULT_TIMEOUT,
        api_url: str = TAVILY_API_URL,
    ) -> None:
        self.api_key = api_key or os.environ.get("TAVILY_API_KEY")
        self.timeout = timeout
        self.api_url = api_url

    def search(self, query: str, top_k: int = 5) -> List[SearchResult]:
        if not self.api_key:
            raise SearchError(
                "TAVILY_API_KEY is not set. Set it in .env or process environment "
                "to use the tavily backend, or switch SEARCH_BACKEND=mock."
            )
        payload: dict[str, Any] = {
            "api_key": self.api_key,
            "query": query,
            "max_results": top_k,
            "search_depth": "basic",
        }
        try:
            response = httpx.post(self.api_url, json=payload, timeout=self.timeout)
            response.raise_for_status()
            data = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise SearchError(f"Tavily search failed: {exc}") from exc

        results: List[SearchResult] = []
        for item in data.get("results", [])[:top_k]:
            results.append(
                {
                    "title": item.get("title", ""),
                    "url": item.get("url", ""),
                    "snippet": item.get("content", ""),
                    "source_type": "tavily",
                }
            )
        return results
