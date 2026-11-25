"""提示词模板 API 测试"""



def test_list_prompts_initializes_defaults(client):
    """首次访问应自动写入默认模板"""
    resp = client.get("/api/prompts")
    assert resp.status_code == 200
    prompts = resp.json()
    roles = {p["role"] for p in prompts}
    assert {"initiator", "evolver", "validator", "compressor"} <= roles


def test_list_prompts_is_idempotent(client, tmp_db):
    """重复调用不应重复插入"""
    client.get("/api/prompts")
    client.get("/api/prompts")
    assert len(tmp_db.get_all_prompts()) == 4


def test_get_prompt(client):
    prompts = client.get("/api/prompts").json()
    pid = prompts[0]["id"]

    resp = client.get(f"/api/prompts/{pid}")
    assert resp.status_code == 200
    assert resp.json()["id"] == pid


def test_get_prompt_not_found(client):
    resp = client.get("/api/prompts/nonexistent")
    assert resp.status_code == 404


def test_create_prompt(client):
    resp = client.post("/api/prompts", json={
        "role": "custom",
        "name": "自定义角色",
        "description": "说明",
        "prompt_template": "模板内容 {user_requirement}",
    })
    assert resp.status_code == 200
    body = resp.json()
    assert body["role"] == "custom"
    assert body["prompt_template"] == "模板内容 {user_requirement}"


def test_create_prompt_uses_role_as_id(client):
    """prompt_id 取 role，同 role 会覆盖"""
    client.post("/api/prompts", json={
        "role": "dup", "name": "第一次", "prompt_template": "A",
    })
    resp = client.post("/api/prompts", json={
        "role": "dup", "name": "第二次", "prompt_template": "B",
    })
    assert resp.json()["id"] == "dup"
    assert resp.json()["name"] == "第二次"


def test_update_prompt(client):
    prompts = client.get("/api/prompts").json()
    pid = prompts[0]["id"]

    resp = client.put(f"/api/prompts/{pid}", json={"prompt_template": "新模板"})
    assert resp.status_code == 200
    assert resp.json()["prompt_template"] == "新模板"


def test_update_prompt_keeps_unspecified_fields(client):
    prompts = client.get("/api/prompts").json()
    pid = prompts[0]["id"]
    original_name = prompts[0]["name"]

    resp = client.put(f"/api/prompts/{pid}", json={"prompt_template": "新模板"})
    assert resp.json()["name"] == original_name


def test_update_prompt_not_found(client):
    resp = client.put("/api/prompts/nonexistent", json={"prompt_template": "x"})
    assert resp.status_code == 404


def test_delete_prompt(client):
    prompts = client.get("/api/prompts").json()
    pid = prompts[0]["id"]

    resp = client.delete(f"/api/prompts/{pid}")
    assert resp.status_code == 200
    assert resp.json()["success"] is True

    remaining = {p["id"] for p in client.get("/api/prompts").json()}
    assert pid not in remaining


def test_delete_prompt_not_found(client):
    resp = client.delete("/api/prompts/nonexistent")
    assert resp.status_code == 404


def test_default_prompt_templates_contain_required_placeholders(client):
    """模板必须含对应占位符，否则 format 会抛 KeyError"""
    placeholders = {
        "initiator": ["{user_requirement}"],
        "evolver": ["{user_requirement}", "{previous_role}", "{previous_response}", "{user_intervention}"],
        "validator": ["{user_requirement}", "{debate_history}", "{user_final_notes}"],
        "compressor": ["{long_context}"],
    }

    for prompt in client.get("/api/prompts").json():
        role = prompt["role"]
        if role not in placeholders:
            continue
        for ph in placeholders[role]:
            assert ph in prompt["prompt_template"], f"{role} 模板缺少占位符 {ph}"
