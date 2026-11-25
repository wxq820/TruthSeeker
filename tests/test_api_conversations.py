"""对话与消息 API 测试"""



def test_create_conversation(client, tmp_db):
    resp = client.post("/api/conversations", json={"title": "新对话", "preview": "预览内容"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["title"] == "新对话"
    assert body["preview"] == "预览内容"
    assert body["is_pinned"] is False

    assert tmp_db.get_conversation(body["id"]) is not None


def test_list_conversations(client):
    client.post("/api/conversations", json={"title": "第一个"})
    client.post("/api/conversations", json={"title": "第二个"})

    convs = client.get("/api/conversations").json()
    assert len(convs) == 2
    assert {c["title"] for c in convs} == {"第一个", "第二个"}


def test_get_conversation(client):
    conv_id = client.post("/api/conversations", json={"title": "查我"}).json()["id"]
    resp = client.get(f"/api/conversations/{conv_id}")
    assert resp.status_code == 200
    assert resp.json()["title"] == "查我"


def test_get_conversation_not_found(client):
    resp = client.get("/api/conversations/nonexistent")
    assert resp.status_code == 404


def test_update_conversation_title_and_pin(client):
    conv_id = client.post("/api/conversations", json={"title": "旧标题"}).json()["id"]
    resp = client.put(f"/api/conversations/{conv_id}", json={"title": "新标题", "is_pinned": True})
    assert resp.status_code == 200
    body = resp.json()
    assert body["title"] == "新标题"
    assert body["is_pinned"] is True


def test_update_conversation_not_found(client):
    resp = client.put("/api/conversations/nonexistent", json={"title": "x"})
    assert resp.status_code == 404


def test_delete_conversation_removes_messages(client, tmp_db):
    conv_id = client.post("/api/conversations", json={"title": "待删"}).json()["id"]
    client.post("/api/conversations/messages", json={
        "conversation_id": conv_id, "role": "user", "content": "你好",
    })

    resp = client.delete(f"/api/conversations/{conv_id}")
    assert resp.status_code == 200
    assert tmp_db.get_conversation(conv_id) is None
    assert tmp_db.get_conversation_messages(conv_id) == []


def test_delete_conversation_not_found(client):
    resp = client.delete("/api/conversations/nonexistent")
    assert resp.status_code == 404


def test_send_message(client):
    conv_id = client.post("/api/conversations", json={"title": "对话"}).json()["id"]
    resp = client.post("/api/conversations/messages", json={
        "conversation_id": conv_id,
        "role": "model",
        "content": "模型回答",
        "model_name": "gpt-4o",
        "vendor": "openai",
        "role_type": "evolver",
        "tokens_used": 42,
    })
    assert resp.status_code == 200
    body = resp.json()
    assert body["content"] == "模型回答"
    assert body["model_name"] == "gpt-4o"
    assert body["role_type"] == "evolver"
    assert body["tokens_used"] == 42


def test_send_message_to_missing_conversation(client):
    resp = client.post("/api/conversations/messages", json={
        "conversation_id": "ghost", "role": "user", "content": "x",
    })
    assert resp.status_code == 404


def test_get_messages_in_order(client):
    conv_id = client.post("/api/conversations", json={"title": "对话"}).json()["id"]
    for i in range(3):
        client.post("/api/conversations/messages", json={
            "conversation_id": conv_id, "role": "user", "content": f"消息{i}",
        })

    msgs = client.get(f"/api/conversations/{conv_id}/messages").json()
    assert [m["content"] for m in msgs] == ["消息0", "消息1", "消息2"]


def test_get_messages_not_found(client):
    resp = client.get("/api/conversations/nonexistent/messages")
    assert resp.status_code == 404


def test_update_message_content(client):
    """流式完成后回填完整内容"""
    conv_id = client.post("/api/conversations", json={"title": "对话"}).json()["id"]
    msg_id = client.post("/api/conversations/messages", json={
        "conversation_id": conv_id, "role": "model", "content": "流式片段",
    }).json()["id"]

    resp = client.put(f"/api/conversations/messages/{msg_id}", params={"content": "完整内容"})
    assert resp.status_code == 200
    assert resp.json()["content"] == "完整内容"


def test_update_message_not_found(client):
    resp = client.put("/api/conversations/messages/ghost", params={"content": "x"})
    assert resp.status_code == 404


def test_auto_title_without_user_message(client):
    """没有用户消息时不应生成标题"""
    conv_id = client.post("/api/conversations", json={"title": "原标题"}).json()["id"]
    resp = client.post(f"/api/conversations/{conv_id}/auto-title")
    assert resp.status_code == 200
    body = resp.json()
    assert body["updated"] is False
    assert body["title"] == "原标题"


def test_auto_title_without_enabled_model(client):
    """没有启用模型时应静默保留原标题"""
    conv_id = client.post("/api/conversations", json={"title": "原标题"}).json()["id"]
    client.post("/api/conversations/messages", json={
        "conversation_id": conv_id, "role": "user", "content": "帮我分析一下",
    })

    resp = client.post(f"/api/conversations/{conv_id}/auto-title")
    assert resp.status_code == 200
    assert resp.json()["updated"] is False


def test_auto_title_not_found(client):
    resp = client.post("/api/conversations/nonexistent/auto-title")
    assert resp.status_code == 404


def test_auto_title_generates_from_first_user_message(client, tmp_db, models_env, monkeypatch):
    """用第一个启用模型根据首条用户消息生成标题"""
    import api.routes.tasks as tasks_mod

    models_env["m1"] = {
        "id": "m1", "vendor": "openai", "model_name": "gpt-4o",
        "api_key": "k", "base_url": "https://api.openai.com/v1",
        "enable": True, "sort_index": 1, "display_name": None,
    }

    async def fake_call(model_info, messages):
        # 断言提示词里带了用户问题
        assert "帮我分析这个方案" in messages[0]["content"]
        return '  "优化后的标题"  '

    monkeypatch.setattr(tasks_mod, "_call_model", fake_call)

    conv_id = client.post("/api/conversations", json={"title": "原标题"}).json()["id"]
    client.post("/api/conversations/messages", json={
        "conversation_id": conv_id, "role": "user", "content": "帮我分析这个方案",
    })

    resp = client.post(f"/api/conversations/{conv_id}/auto-title")
    assert resp.status_code == 200
    body = resp.json()
    assert body["updated"] is True
    # 引号应被剥离
    assert body["title"] == "优化后的标题"
    assert tmp_db.get_conversation(conv_id)["title"] == "优化后的标题"


def test_auto_title_keeps_original_on_model_error(client, models_env, monkeypatch):
    """模型调用失败时应静默保留原标题，不应报错"""
    import api.routes.tasks as tasks_mod

    models_env["m1"] = {
        "id": "m1", "vendor": "openai", "model_name": "gpt-4o",
        "api_key": "k", "base_url": "https://api.openai.com/v1",
        "enable": True, "sort_index": 1, "display_name": None,
    }

    async def failing_call(model_info, messages):
        return "[错误] 401 未授权"

    monkeypatch.setattr(tasks_mod, "_call_model", failing_call)

    conv_id = client.post("/api/conversations", json={"title": "原标题"}).json()["id"]
    client.post("/api/conversations/messages", json={
        "conversation_id": conv_id, "role": "user", "content": "问题",
    })

    resp = client.post(f"/api/conversations/{conv_id}/auto-title")
    assert resp.status_code == 200
    assert resp.json()["updated"] is False
    assert resp.json()["title"] == "原标题"


def test_auto_title_truncates_long_title(client, models_env, monkeypatch):
    """标题应截断到 30 字以内"""
    import api.routes.tasks as tasks_mod

    models_env["m1"] = {
        "id": "m1", "vendor": "openai", "model_name": "gpt-4o",
        "api_key": "k", "base_url": "https://api.openai.com/v1",
        "enable": True, "sort_index": 1, "display_name": None,
    }

    async def fake_call(model_info, messages):
        return "标" * 50

    monkeypatch.setattr(tasks_mod, "_call_model", fake_call)

    conv_id = client.post("/api/conversations", json={"title": "原标题"}).json()["id"]
    client.post("/api/conversations/messages", json={
        "conversation_id": conv_id, "role": "user", "content": "问题",
    })

    resp = client.post(f"/api/conversations/{conv_id}/auto-title")
    assert len(resp.json()["title"]) == 30
