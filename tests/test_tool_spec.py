"""工具描述格式转换测试（OpenAI / Anthropic）。"""

from core.tool_spec import (
    ToolSpec,
    parse_tool_name,
    to_anthropic_tools,
    to_openai_tools,
)


def _sample_specs():
    return [
        ToolSpec(
            name="web_search",
            description="联网搜索",
            parameters={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "查询词"},
                    "top_k": {"type": "integer", "description": "返回条数"},
                },
                "required": ["query"],
            },
        ),
        ToolSpec(
            name="kb_search",
            description="检索内部知识库",
            parameters={
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
        ),
    ]


def test_single_spec_to_openai():
    spec = _sample_specs()[0]
    result = spec.to_openai()
    assert result["type"] == "function"
    assert result["function"]["name"] == "web_search"
    assert result["function"]["description"] == "联网搜索"
    params = result["function"]["parameters"]
    assert params["type"] == "object"
    assert "query" in params["properties"]
    assert params["required"] == ["query"]


def test_single_spec_to_anthropic():
    spec = _sample_specs()[0]
    result = spec.to_anthropic()
    assert result["name"] == "web_search"
    assert result["description"] == "联网搜索"
    assert result["input_schema"]["type"] == "object"
    assert "query" in result["input_schema"]["properties"]


def test_openai_tools_multiple():
    tools = to_openai_tools(_sample_specs())
    assert len(tools) == 2
    assert [t["function"]["name"] for t in tools] == ["web_search", "kb_search"]


def test_anthropic_tools_multiple():
    tools = to_anthropic_tools(_sample_specs())
    assert len(tools) == 2
    assert [t["name"] for t in tools] == ["web_search", "kb_search"]
    assert all("input_schema" in t for t in tools)


def test_empty_parameters_get_object_schema():
    spec = ToolSpec(name="ping", description="ping")
    assert spec.to_openai()["function"]["parameters"] == {
        "type": "object",
        "properties": {},
    }


def test_parse_tool_name_openai():
    call = {"function": {"name": "web_search", "arguments": "{}"}}
    assert parse_tool_name(call, "openai") == "web_search"


def test_parse_tool_name_anthropic():
    call = {"name": "kb_search", "input": {"query": "x"}}
    assert parse_tool_name(call, "anthropic") == "kb_search"
