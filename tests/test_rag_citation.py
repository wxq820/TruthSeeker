"""D5: 段落级引用溯源测试（格式化/解析/偏移还原/落库/API）。"""

import json
from pathlib import Path

from api.routes.rag import DOCS_DIR
from core.prompt_engine import PromptEngine
from db.database import Database
from fastapi.testclient import TestClient
from rag.chunking import chunk_markdown_file
from rag.citation import (
    citation_instruction,
    format_citation,
    format_conflict,
    format_uncertain,
    parse_citations,
    parse_conflicts,
    parse_uncertain,
    restore_passage,
    verify_citation,
)
from utils.state_enum import ModelResponse, ModelStatus, RoleType

ROOT = Path(__file__).resolve().parents[1]
DOC = DOCS_DIR / "01-api-design.md"


def _chunk():
    return chunk_markdown_file(DOC)[3].to_dict()


def test_format_parse_and_verify_roundtrip():
    chunk = _chunk()
    ref = format_citation(chunk)
    parsed = parse_citations("根据规范 " + ref + " 得出结论")
    assert len(parsed) == 1
    c = parsed[0]
    assert c["doc_id"] == chunk["doc_id"]
    assert c["start_char"] == chunk["start_char"]
    assert c["end_char"] == chunk["end_char"]
    assert c["heading_path"] == chunk["heading_path"]
    assert verify_citation(c, DOC)
    passage = restore_passage(DOC, c["start_char"], c["end_char"])
    assert passage == chunk["content"]


def test_restore_passage_rejects_bad_ranges_and_paths(tmp_path):
    assert restore_passage(DOC, -1, 10) is None
    assert restore_passage(DOC, 10, 5) is None
    assert restore_passage(DOC, 0, 10**9) is None
    assert restore_passage(tmp_path / "missing.md", 0, 10) is None
    bad = tmp_path / "bad.md"
    bad.write_bytes(b"\xff\xfe")
    assert restore_passage(bad, 0, 1) is None


def test_uncertain_and_conflict_markers():
    text = format_uncertain("待核实") + format_conflict(["[REF a:0:0:1|h|q]", "[REF b:0:0:1|h|q]"])
    uncertain = parse_uncertain(text)
    conflicts = parse_conflicts(text)
    assert len(uncertain) == 1 and uncertain[0]["text"] == "待核实"
    assert len(conflicts) == 1 and "vs" in conflicts[0]["text"]


def test_prompt_engine_injects_citation_rules_for_debate_roles():
    engine = PromptEngine()
    evolver = engine.build_evolver_prompt("需求", "立论者", "发言")[-1]["content"]
    validator = engine.build_validator_prompt("需求", "历程")[-1]["content"]
    initiator = engine.build_initiator_prompt("需求")[-1]["content"]
    rule = citation_instruction().strip()
    assert rule in evolver and rule in validator
    assert rule not in initiator
    assert "[REF" in rule and "[UNCERTAIN" in rule and "[CONFLICT" in rule


def test_citations_persist_with_model_response(tmp_path):
    db = Database(str(tmp_path / "test.db"))
    response = ModelResponse(
        model_id="m1", model_name="test", vendor="mock", role=RoleType.EVOLVER,
        content="test", tokens_used=1, status=ModelStatus.SUCCESS,
    )
    citations = parse_citations("引用 " + format_citation(_chunk()))
    assert db.save_model_response("t1", response, 1, 0, citations=citations)
    with db.get_connection() as conn:
        row = conn.execute("SELECT citations FROM model_responses WHERE task_id = 't1'").fetchone()
    assert json.loads(row["citations"]) == citations


def test_rag_document_and_passage_api():
    from main import app

    client = TestClient(app)
    doc = client.get("/api/rag/documents/01-api-design")
    assert doc.status_code == 200
    assert "适用范围" in doc.json()["content"]

    chunk = _chunk()
    passage = client.get(
        "/api/rag/documents/01-api-design/passage",
        params={"start_char": chunk["start_char"], "end_char": chunk["end_char"]},
    )
    assert passage.status_code == 200
    assert passage.json()["content"] == chunk["content"]

    assert client.get("/api/rag/documents/../../../.secret.key").status_code in (400, 404, 422)
    assert client.get("/api/rag/documents/nope").status_code == 404
    assert client.get(
        "/api/rag/documents/01-api-design/passage",
        params={"start_char": 0, "end_char": 10**9},
    ).status_code == 400


def test_rag_search_api_returns_citation_fields():
    from main import app

    client = TestClient(app)
    res = client.get("/api/rag/search", params={"q": "API 资源标识符 UUID", "top_k": 3})
    assert res.status_code == 200
    data = res.json()
    assert 1 <= len(data) <= 3
    for field in ("doc_id", "doc_name", "heading_path", "start_char", "end_char", "content", "score"):
        assert field in data[0]
