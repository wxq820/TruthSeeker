# TruthSeeker 后端 API

Multi-Agent 辩论系统的 FastAPI 后端服务。

## 项目结构

```
backend/
├── main.py              # FastAPI 入口，路由注册
├── requirements.txt     # Python 依赖
├── api/
│   ├── routes/
│   │   ├── tasks.py     # 辩论任务 API
│   │   ├── models.py    # 模型管理 API
│   │   └── websocket.py # WebSocket 实时通信
│   └── __init__.py
└── data/
    └── models.json      # 模型配置存储（由前端管理）
```

## 快速开始

### 1. 安装依赖

```bash
cd backend
pip install -r requirements.txt
```

### 2. 启动服务器

```bash
uvicorn main:app --reload --port 8000
```

### 3. 访问 API 文档

打开浏览器访问 http://localhost:8000/docs

## 支持的模型厂商

| 厂商 | Vendor 标识 | API 格式 | Base URL 示例 |
|------|-------------|----------|---------------|
| OpenAI | `openai` | OpenAI Chat Completions | `https://api.openai.com/v1` |
| Claude | `anthropic` / `claude` | OpenAI 兼容或原生 | `https://api.anthropic.com` |
| DeepSeek | `deepseek` | OpenAI 兼容 | `https://api.deepseek.com/v1` |
| Groq | `groq` | OpenAI 兼容 | `https://api.groq.com/openai/v1` |
| 阿里通义 | `dashscope` / `ali` | 通义千问兼容 | `https://dashscope.aliyuncs.com/compatible-mode/v1` |
| 火山引擎 | `volcengine` / `douyin` | OpenAI 兼容 | `https://ark.cn-beijing.volces.com/api/v3` |

**中转服务**：配置 `base_url` 为中转站地址（如 `https://api.aijws.com`）可绕过官方 API 访问限制。

## API 端点

### 任务管理

| 方法 | 端点 | 描述 |
|------|------|------|
| POST | `/api/tasks` | 创建辩论任务 |
| GET | `/api/tasks` | 获取所有任务 |
| GET | `/api/tasks/{id}` | 获取任务详情 |
| GET | `/api/tasks/{id}/status` | 获取任务状态 |
| POST | `/api/tasks/{id}/start` | 启动辩论 |
| POST | `/api/tasks/{id}/interrupt` | 用户干预 |
| DELETE | `/api/tasks/{id}` | 删除任务 |

### 模型管理

| 方法 | 端点 | 描述 |
|------|------|------|
| GET | `/api/models` | 获取所有模型 |
| GET | `/api/models/enabled` | 获取启用的模型 |
| POST | `/api/models` | 添加模型 |
| PUT | `/api/models/{id}` | 更新模型 |
| DELETE | `/api/models/{id}` | 删除模型 |
| POST | `/api/models/{id}/toggle` | 切换启用状态 |
| POST | `/api/models/validate` | 验证 API Key |

### WebSocket

| 端点 | 描述 |
|------|------|
| WS `/api/ws/{task_id}` | 实时任务更新 |

## WebSocket 消息类型

| 类型 | 说明 |
|------|------|
| `connected` | 连接成功 |
| `state_change` | 状态变化 |
| `streaming` | 流式输出 |
| `model_response` | 模型响应完成 |
| `intervention_acknowledged` | 干预确认 |
| `error` | 错误信息 |

## 辩论状态机

```
INIT → MODEL_GENERATING → WAITING_USER
                         ↓
                    (用户干预)
                         ↓
                   MODEL_GENERATING → ... → ALL_FINISH
```

- **INIT**：任务初始化
- **MODEL_GENERATING**：模型正在生成响应
- **WAITING_USER**：等待用户干预（可继续、修改或停止）
- **ALL_FINISH**：辩论结束
