# TruthSeeker React Frontend

Multi-Agent 辩论系统的 React 前端，基于 Vite + Tailwind CSS + Zustand。

## 快速开始

### 1. 安装依赖

```bash
npm install
```

### 2. 启动开发服务器

```bash
npm run dev
```

### 3. 启动后端服务器（另一个终端）

```bash
cd ../backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

### 4. 访问应用

打开浏览器访问 http://localhost:5173

## 项目结构

```
frontend/
├── src/
│   ├── components/
│   │   ├── layout/     # 布局组件（TopBar, Sidebar, ConfigPanel, BottomInput）
│   │   └── chat/        # 聊天组件（WelcomeCards, ChatBubble, ChatArea）
│   ├── store/          # Zustand 状态管理
│   ├── lib/             # API 客户端和 WebSocket
│   ├── types/           # TypeScript 类型定义
│   ├── App.tsx          # 应用入口
│   └── main.tsx         # React 入口
├── public/              # 静态资源
├── package.json
├── tailwind.config.js
└── vite.config.ts
```

## 技术栈

- **框架**: React 18 + TypeScript
- **构建**: Vite 5
- **样式**: Tailwind CSS
- **状态管理**: Zustand
- **数据获取**: TanStack Query
- **图标**: Lucide React

## 功能

- Codex 桌面端风格的三栏布局
- 实时辩论进度展示
- WebSocket 实时通信
- 模型队列管理
- 会话历史管理
