"""
TruthSeeker Backend - FastAPI Server
Multi-Agent 辩论系统的后端 API 服务
"""

from api.routes import conversations, models, prompts, tasks
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# 创建 FastAPI 应用
app = FastAPI(
    title="TruthSeeker API",
    description="Multi-Agent 辩论系统后端 API",
    version="1.0.0"
)

# 配置 CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(tasks.router, prefix="/api/tasks", tags=["Tasks"])
app.include_router(models.router, prefix="/api/models", tags=["Models"])
app.include_router(conversations.router, prefix="/api/conversations", tags=["Conversations"])
app.include_router(prompts.router, prefix="/api/prompts", tags=["Prompts"])


@app.get("/")
async def root():
    """API 根路径"""
    return {"message": "TruthSeeker API", "version": "1.0.0"}


@app.get("/health")
async def health_check():
    """健康检查"""
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
