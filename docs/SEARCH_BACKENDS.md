# C2 搜索后端真实调用记录

## Wikipedia 后端验证 (2026-12-15)

**环境**：`wikipedia` backend，`language=zh`，`timeout=10s`，真实外网调用。

**调用**：

```python
from truthseeker_tools.tools.backends.wikipedia import WikipediaBackend
results = WikipediaBackend(language="zh", timeout=10).search("模型上下文协议", top_k=3)
```

**返回结果**（原文记录）：

```json
[
  {
    "title": "模型上下文协议",
    "url": "https://zh.wikipedia.org/wiki/%E6%A8%A1%E5%9E%8B%E4%B8%8A%E4%B8%8B%E6%96%87%E5%8D%8F%E8%AE%AE",
    "snippet": "",
    "source_type": "wikipedia"
  }
]
```

**结论**：
- 中文 Wikipedia `opensearch` API 调用成功，返回统一结构 `{title, url, snippet, source_type}`。
- 结果条数受 API 实际命中影响（top_k=3 但仅 1 条命中）。
- `snippet` 为空是 opensearch 对该词条无描述所致，属正常情况；工具层保留空串，不做臆造。

## Tavily 后端

**状态**：代码就绪，缺 `TAVILY_API_KEY` 时抛出清晰错误（`SearchError: TAVILY_API_KEY is not set...`），不崩溃。未做真实调用（无 key）。测试使用 httpx MockTransport 验证请求构造与结果解析。
