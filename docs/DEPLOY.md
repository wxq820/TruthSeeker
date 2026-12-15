# 部署指南（A7）

## 一句话

```bash
cp .env.example .env      # 可选：填入真实 API key（也可在前端设置页保存）
docker compose up -d --build
curl http://localhost:8000/health   # {"status":"healthy"}
```

浏览器打开 `http://localhost:8000` 即可使用（单容器由 FastAPI 同时托管前端静态资源与 API）。

## 目录与架构

- `Dockerfile`：两阶段构建。Stage 1 用 Node 20 构建 `frontend/dist`，Stage 2 用 Python 3.11 slim 运行 FastAPI，并把 dist 复制到 `/app/static`。
- `docker-compose.yml`：构建并运行单容器，命名卷 `ts-data` 挂载到 `/app/data`。
- `docker-compose.yml` 的 `env_file` 是**可选**的（没有 `.env` 也能启动，此时只能跑 mock/无模型辩论）。
- `backend/main.py`：检测到 `/app/static` 存在时，挂载 `/assets` 并给前端路由做 SPA 回退；本地开发（`static/` 不存在）不受影响。

## 从 clone 到跑起来

1. 克隆仓库并进入项目根目录。
2. （可选）`cp .env.example .env`，填入你的模型 key。key 不会进入镜像（`.dockerignore` 排除 `.env`），只通过 `env_file` 在运行时注入。
3. `docker compose up -d --build`。首次构建会下载 Node/Python 基础镜像与 pip/npm 依赖，约几分钟。
4. 验证：
   ```bash
   curl http://localhost:8000/health
   curl -s -o NUL -w "%{http_code}" http://localhost:8000/   # Windows PowerShell；应为 200
   ```
5. 在前端「模型配置」里填写 key 并保存：已加密写入卷内 `data/models.json`，主密钥 `data/.secret.key`（权限 0600）。

## 数据持久化与备份

- 卷 `ts-data` 保存：`data/models.json`（加密配置）、`data/.secret.key`（主密钥）、`data/db/history.db`、后续 D 阶段的 `data/chroma/` 向量索引。
- `docker compose down` **不会**删除卷；`docker compose down -v` 会删除全部数据（包括密钥文件），请勿误用。
- 备份 = 备份整个卷。`docker compose down -v` 后即使保留 `models.json` 也无法解密——因为主密钥一起删了，这是刻意的安全设计。

## 密钥与数据边界（务必如实表述）

- `.env`、`data/` 均被 `.dockerignore` 和 `.gitignore` 排除，不会进镜像、不会进 git。
- API key 通过 `.env`（`env_file`）在运行时注入，或由前端保存为密文；**不写入镜像层**。
- 对外表述："内部知识库内容与向量索引不出本机"。**不要**说"数据完全不出内网"——辩论内容与查询词会发送到外部模型 API 与搜索服务。详见 `docs/SECURITY.md`。

## 本地开发（不用 Docker）

```bash
# 后端
pip install -r requirements.txt
uvicorn backend.main:app --port 8000

# 前端（另开终端）
cd frontend && npm install && npm run dev
```

vite dev server 的 `/api` 代理指向 `localhost:8000`，WebSocket 走同源路径。

## 阶段 D 之后才会用到的事项

首次构建镜像时**不会**下载 embedding 模型权重（依赖 `sentence-transformers` 与 `chromadb` 尚未加入 requirements）。等 D3 节点接入后：
- 首次运行会下载 `bge-small-zh-v1.5` 到卷内模型目录（需外网一次），之后离线可用；
- 向量索引落在 `data/chroma/`，随卷持久化；
- 若部署环境无外网，需要提前把模型权重拷进卷。

## 常见问题

- **`docker compose` 报 `.env` 找不到**：`env_file.required: false` 已处理，新版本 compose 支持该语法；若旧版本不支持，请 `cp .env.example .env`。
- **端口 8000 被占用**：改 `docker-compose.yml` 的 `ports` 映射，同时把 `CORS_ALLOW_ORIGINS` 改成新地址。
- **容器里看不到模型配置**：确认挂载的是 `ts-data` 卷，而不是绑定宿主机 `data/`（宿主机 `data/` 里的密钥文件权限需与容器内用户匹配，单容器方案避免了这个问题）。
