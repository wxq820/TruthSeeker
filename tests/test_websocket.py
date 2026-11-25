"""WebSocket 端点测试：连接、状态推送、心跳、断开清理"""


import api.routes.tasks as tasks_mod


def test_websocket_connects_and_receives_connected_message(client):
    """连接已存在的任务应立即收到 connected 消息，含当前状态"""
    task_id = client.post("/api/tasks", json={"requirement": "辩题"}).json()["task_id"]

    with client.websocket_connect(f"/api/tasks/ws/{task_id}") as ws:
        msg = ws.receive_json()
        assert msg["type"] == "connected"
        assert msg["task_id"] == task_id
        assert msg["state"] == "INIT"


def test_websocket_connect_for_unknown_task(client):
    """未知任务连接成功但不推送 connected（没有状态可发）"""
    with client.websocket_connect("/api/tasks/ws/ghost") as ws:
        # 不应收到任何消息；用 ping 验证链路是通的
        ws.send_json({"type": "ping"})
        msg = ws.receive_json()
        assert msg["type"] == "pong"


def test_websocket_ping_pong(client):
    with client.websocket_connect("/api/tasks/ws/ghost") as ws:
        ws.send_json({"type": "ping"})
        assert ws.receive_json()["type"] == "pong"


def test_websocket_get_status(client):
    task_id = client.post("/api/tasks", json={"requirement": "辩题"}).json()["task_id"]

    with client.websocket_connect(f"/api/tasks/ws/{task_id}") as ws:
        ws.receive_json()  # connected
        ws.send_json({"type": "get_status"})
        msg = ws.receive_json()
        assert msg["type"] == "status_update"
        assert msg["task_id"] == task_id
        assert msg["state"] == "INIT"


def test_websocket_get_status_for_unknown_task_is_ignored(client):
    """未知任务收到 get_status 不应崩溃，也不应回复"""
    with client.websocket_connect("/api/tasks/ws/ghost") as ws:
        ws.send_json({"type": "get_status"})
        ws.send_json({"type": "ping"})
        # get_status 被忽略，下一条应是 pong
        assert ws.receive_json()["type"] == "pong"


def test_websocket_receives_state_change_pushed_by_api(client):
    """HTTP 端点触发的状态推送应到达 WebSocket 客户端"""
    task_id = client.post("/api/tasks", json={"requirement": "辩题"}).json()["task_id"]

    with client.websocket_connect(f"/api/tasks/ws/{task_id}") as ws:
        ws.receive_json()  # connected

        # start 端点会向该任务推送 state_change
        resp = client.post(f"/api/tasks/{task_id}/start")
        assert resp.status_code == 200

        msg = ws.receive_json()
        assert msg["type"] == "state_change"
        assert msg["new_state"] == "MODEL_GENERATING"
        assert msg["task_id"] == task_id


def test_websocket_disconnect_removes_connection(client):
    """断开连接后应从连接表中清理，避免连接泄漏"""
    import time

    task_id = client.post("/api/tasks", json={"requirement": "辩题"}).json()["task_id"]

    with client.websocket_connect(f"/api/tasks/ws/{task_id}") as ws:
        ws.receive_json()
        assert task_id in tasks_mod.manager.active_connections

    # 断开是异步处理的，稍等一下再断言
    for _ in range(50):
        if task_id not in tasks_mod.manager.active_connections:
            break
        time.sleep(0.02)

    assert task_id not in tasks_mod.manager.active_connections


async def test_manager_send_message_to_unknown_task_is_noop():
    """给不存在的连接发消息不应抛异常"""
    await tasks_mod.manager.send_message("ghost", {"type": "ping"})


async def test_manager_connect_and_disconnect():
    """ConnectionManager 的连接生命周期"""
    sent = []

    class FakeWebSocket:
        async def accept(self):
            pass

        async def send_json(self, message):
            sent.append(message)

    ws = FakeWebSocket()
    await tasks_mod.manager.connect("t1", ws)
    assert "t1" in tasks_mod.manager.active_connections

    await tasks_mod.manager.send_message("t1", {"type": "ping"})
    assert sent == [{"type": "ping"}]

    tasks_mod.manager.disconnect("t1")
    assert "t1" not in tasks_mod.manager.active_connections


async def test_manager_disconnect_unknown_task_is_safe():
    """清理不存在的连接不应抛异常"""
    tasks_mod.manager.disconnect("ghost")


async def test_manager_broadcast_to_all():
    """broadcast 应推给所有连接"""
    sent = []

    class FakeWebSocket:
        def __init__(self):
            self.accepted = False

        async def accept(self):
            self.accepted = True

        async def send_json(self, message):
            sent.append(message)

    ws1, ws2 = FakeWebSocket(), FakeWebSocket()
    await tasks_mod.manager.connect("t1", ws1)
    await tasks_mod.manager.connect("t2", ws2)

    await tasks_mod.manager.broadcast({"type": "broadcast"})

    assert sent == [{"type": "broadcast"}, {"type": "broadcast"}]
    tasks_mod.manager.disconnect("t1")
    tasks_mod.manager.disconnect("t2")
