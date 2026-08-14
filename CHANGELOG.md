# TruthSeeker 开发记录

> 本文档记录项目的开发进度、已完成功能和待办事项。
> **注意**: 每次代码修改后由 AI 自动追加记录。

---

## 2026-07-20 ~ 2026-07-23 开发迭代

### 已完成

- **已记录**: 详见下方每日明细

### 待完成

- [ ] 流式输出（模型响应逐字显示）
- [ ] 角色配置对勾逻辑
- [ ] 对话标题自动生成
- [ ] 辩论流程完整实现

---

## 每日明细

### 2026-07-23

#### 已完成

- **16:00**: 初始 CHANGELOG 创建
  - 文件: `CHANGELOG.md`
  - 改动: 创建开发记录文档

---

## 项目结构

```
TruthSeeker/
├── backend/              # FastAPI 后端
│   ├── api/routes/       # API 路由
│   └── main.py
├── frontend/              # React 前端
│   └── src/
│       ├── components/  # UI 组件
│       ├── lib/api.ts   # API 客户端
│       └── store/       # 状态管理
├── core/                 # 核心逻辑
│   └── prompt_engine.py
├── db/                   # 数据库
│   └── database.py
├── scripts/              # 工具脚本
│   └── update_changelog.py
└── CHANGELOG.md          # 开发记录
```

---

## 数据库表

### prompts 表
```sql
CREATE TABLE prompts (
    id TEXT PRIMARY KEY,
    role TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT,
    prompt_template TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
```

---

*最后更新: 2026-07-23*

---

## 2026-08-12


### 2026-08-12 16:59

- **变更**: Initial commit: TruthSeeker project
- **文件**: 


