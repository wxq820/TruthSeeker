"""wikipedia 搜索后端：免 key，使用 Wikipedia REST API。"""

from typing import Any, List

import httpx
from truthseeker_tools.tools.search import DEFAULT_TIMEOUT, SearchError, SearchResult

WIKI_API = {
    "zh": "https://zh.wikipedia.org/w/api.php",
    "en": "https://en.wikipedia.org/w/api.php",
}


class WikipediaBackend:
    """调用 Wikipedia opensearch API；默认中文，可指定 language。"""

    name = "wikipedia"

    def __init__(self, language: str = "zh", timeout: int = DEFAULT_TIMEOUT) -> None:
        if language not in WIKI_API:
            raise SearchError(f"Unsupported wikipedia language: {language}")
        self.language = language
        self.timeout = timeout

    def search(self, query: str, top_k: int = 5) -> List[SearchResult]:
        params = {
            "action": "opensearch",
            "search": query,
            "limit": min(top_k, 20),
            "namespace": 0,
            "format": "json",
        }
        try:
            response = httpx.get(
                WIKI_API[self.language],
                params=params,
                timeout=self.timeout,
                headers={"User-Agent": "TruthSeeker/0.1 (research tool)"},
            )
            response.raise_for_status()
            payload: Any = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise SearchError(f"Wikipedia search failed: {exc}") from exc

        # opensearch 返回 [query, titles, descriptions, urls]
        if not isinstance(payload, list) or len(payload) < 4:
            return []
        _, titles, descriptions, urls = payload[:4]
        results: List[SearchResult] = []
        for i, title in enumerate(titles):
            results.append(
                {
                    "title": title,
                    "url": urls[i] if i < len(urls) else "",
                    "snippet": descriptions[i] if i < len(descriptions) else "",
                    "source_type": "wikipedia",
                }
            )
        return results[:top_k]
