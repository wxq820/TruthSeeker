# TruthSeeker

Multi-Agent AI 辩论系统，让多个 AI 模型协作辩论、逐步深化对问题的理解。

## 功能特性

- 多模型协作：支持 OpenAI、Claude、DeepSeek、Groq、阿里通义、火山引擎等
- 动态辩论：通过多轮对话让 AI 逐步完善论点
- 实时交互：WebSocket 实时推送辩论进度
- 用户干预：随时介入修改方向或终止辩论
- 上下文压缩：长对话自动压缩保持效率

## 技术架构

```
TruthSeeker/
├── backend/          # FastAPI 后端
│   ├── api/routes/   # API 路由
│   └── data/         # 模型配置存储
├── core/             # 核心模块
│   ├── model_gateway.py      # 多模型适配器
│   ├── state_machine.py      # 辩论状态机
│   ├── prompt_engine.py      # 提示词引擎
│   ├── context_compressor.py # 上下文压缩
│   └── breakpoint_manager.py # 断点管理
├── frontend/         # React 前端
│   └── src/
│       ├── components/  # UI 组件
│       ├── lib/         # API/WebSocket
│       └── store/       # 状态管理
└── db/               # SQLite 数据库
```

## 快速开始

### 后端

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

### 前端

```bash
cd frontend
npm install
npm run dev
```

访问 http://localhost:5173

## 配置模型

1. 打开设置页面
2. 添加模型，填写：
   - 厂商（OpenAI / Claude / DeepSeek 等）
   - 模型名称
   - API Key
   - Base URL（可选，使用中转服务时填写）

## 辩论流程

1. 输入辩题，选择参与模型
2. 系统自动调度模型轮流发言
3. 每轮结束后可干预：
   - **继续**：进入下一轮
   - **修改**：注入修正意见
   - **停止**：终止辩论
4. 最终得出综合结论
