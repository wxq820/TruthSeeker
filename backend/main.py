"""
TruthSeeker Backend - FastAPI Server
Multi-Agent 辩论系统的后端 API 服务
"""

import os
import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

# 确保导入路径生效：支持 "python -c 'import backend.main'" 和 "cd backend && python -c 'import main'"
_this_dir = Path(__file__).parent.resolve()
_root_dir = _this_dir.parent.resolve()
if str(_this_dir) not in sys.path:
    sys.path.insert(0, str(_this_dir))
if str(_root_dir) not in sys.path:
    sys.path.insert(0, str(_root_dir))

from api.routes import conversations, models, prompts, rag, tasks

# 创建 FastAPI 应用
app = FastAPI(
    title="TruthSeeker API",
    description="Multi-Agent 辩论系统后端 API",
    version="1.0.0"
)

# CORS：开发环境 vite 端口 + 同一容器同域访问时不需要，但保留便于混合部署
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get(
        "CORS_ALLOW_ORIGINS",
        "http://localhost:5173,http://localhost:3000",
    ).split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(tasks.router, prefix="/api/tasks", tags=["Tasks"])
app.include_router(models.router, prefix="/api/models", tags=["Models"])
app.include_router(conversations.router, prefix="/api/conversations", tags=["Conversations"])
app.include_router(prompts.router, prefix="/api/prompts", tags=["Prompts"])
app.include_router(rag.router, prefix="/api/rag", tags=["RAG"])


@app.get("/")
async def root():
    """API 根路径"""
    return {"message": "TruthSeeker API", "version": "1.0.0"}


@app.get("/health")
async def health_check():
    """健康检查"""
    return {"status": "healthy"}


# 单容器部署：若镜像内存在前端 dist 目录，则由 FastAPI 直接托管（含 SPA 回退）。
# 本地开发时 dist 不存在，此分支不生效，仍由 vite dev server 提供页面。
_static_dir = _root_dir / "static"
if _static_dir.is_dir():
    app.mount("/assets", StaticFiles(directory=_static_dir / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa_fallback(full_path: str):
        candidate = (_static_dir / full_path).resolve()
        if candidate.is_file() and candidate.is_relative_to(_static_dir.resolve()):
            return FileResponse(candidate)
        return FileResponse(_static_dir / "index.html")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
