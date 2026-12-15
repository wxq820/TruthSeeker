"""搜索后端测试：三种后端各 ≥2 个用例，统一返回结构，配置切换，超时控制。"""

import pytest
from truthseeker_tools.tools.backends.mock import MockBackend
from truthseeker_tools.tools.backends.tavily import TavilyBackend
from truthseeker_tools.tools.backends.wikipedia import WikipediaBackend
from truthseeker_tools.tools.registry import SearchRegistry, create_search_registry
from truthseeker_tools.tools.search import SearchError


def assert_result_shape(result):
    assert set(result.keys()) == {"title", "url", "snippet", "source_type"}
    assert all(isinstance(result[k], str) for k in result)


# ---------- mock 后端 ----------

def test_mock_matches_keyword():
    results = MockBackend().search("python programming", top_k=5)
    assert len(results) == 2
    assert all(r["source_type"] == "mock" for r in results)
    for r in results:
        assert_result_shape(r)


def test_mock_default_and_topk():
    backend = MockBackend()
    default = backend.search("完全不相关的问题")
    assert len(default) == 1
    assert "mock" in default[0]["snippet"]
    limited = backend.search("python", top_k=1)
    assert len(limited) == 1


# ---------- wikipedia 后端（mock transport，免真实网络） ----------

def test_wikipedia_search(monkeypatch):
    import httpx

    def handler(request: httpx.Request) -> httpx.Response:
        assert "opensearch" in request.url.params.get("action", "")
        assert request.url.params.get("search") == "Python"
        return httpx.Response(
            200,
            json=[
                "Python",
                ["Python", "Python (programming language)"],
                ["A programming language", "High-level language"],
                [
                    "https://zh.wikipedia.org/wiki/Python",
                    "https://zh.wikipedia.org/wiki/Python_(programming_language)",
                ],
            ],
        )

    monkeypatch.setattr(
        "truthseeker_tools.tools.backends.wikipedia.httpx.get",
        lambda url, **kwargs: httpx.Client(transport=httpx.MockTransport(handler)).get(
            url, **kwargs
        ),
    )

    results = WikipediaBackend(language="zh").search("Python", top_k=2)
    assert len(results) == 2
    assert results[0]["title"] == "Python"
    assert results[0]["url"].startswith("https://zh.wikipedia.org/")
    assert results[0]["source_type"] == "wikipedia"
    for r in results:
        assert_result_shape(r)


def test_wikipedia_timeout_passed(monkeypatch):
    import httpx

    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[])

    def fake_get(url, **kwargs):
        captured.update(kwargs)
        return httpx.Client(transport=httpx.MockTransport(handler)).get(url, **kwargs)

    monkeypatch.setattr(
        "truthseeker_tools.tools.backends.wikipedia.httpx.get", fake_get
    )
    WikipediaBackend(language="en", timeout=7).search("anything")
    assert captured["timeout"] == 7


def test_wikipedia_http_error_becomes_search_error(monkeypatch):
    import httpx

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, request=request)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(
        "truthseeker_tools.tools.backends.wikipedia.httpx.get",
        lambda *a, **kw: client.get("https://zh.wikipedia.org/w/api.php", **kw),
    )
    with pytest.raises(SearchError, match="Wikipedia search failed"):
        WikipediaBackend().search("x")


# ---------- tavily 后端 ----------

def test_tavily_missing_key_raises_clear_error(monkeypatch):
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    with pytest.raises(SearchError, match="TAVILY_API_KEY is not set"):
        TavilyBackend(api_key=None).search("x")


def test_tavily_search(monkeypatch):
    import httpx

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/search"
        return httpx.Response(
            200,
            json={
                "results": [
                    {"title": "T1", "url": "https://t1.example", "content": "snippet 1"},
                    {"title": "T2", "url": "https://t2.example", "content": "snippet 2"},
                ]
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(
        "truthseeker_tools.tools.backends.tavily.httpx.post",
        lambda url, **kwargs: client.post(url, **kwargs),
    )
    results = TavilyBackend(api_key="test-key", api_url="https://api.tavily.com/search").search(
        "query", top_k=2
    )
    assert len(results) == 2
    assert results[1]["title"] == "T2"
    assert results[0]["source_type"] == "tavily"
    for r in results:
        assert_result_shape(r)


# ---------- 注册表 / 配置切换 ----------

def test_registry_selects_backend():
    assert isinstance(create_search_registry("mock")._instance, MockBackend)
    assert isinstance(create_search_registry("wikipedia")._instance, WikipediaBackend)
    assert isinstance(create_search_registry("tavily")._instance, TavilyBackend)


def test_registry_reads_env(monkeypatch):
    monkeypatch.setenv("SEARCH_BACKEND", "mock")
    assert create_search_registry().backend_name == "mock"


def test_registry_rejects_unknown():
    with pytest.raises(SearchError, match="Unknown search backend"):
        SearchRegistry("bing")


def test_search_backend_all_shapes():
    """三种后端的返回（至少 mock）统一结构，字段齐全。"""
    for result in MockBackend().search("mcp"):
        assert_result_shape(result)
