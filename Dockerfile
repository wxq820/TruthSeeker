# TruthSeeker 单镜像部署：多阶段构建（Node build + Python serve）
# 镜像内只有代码与依赖，无 .env、无 API key、无模型权重（RAG 首次运行下载）。

# ---------- Stage 1: 前端构建 ----------
FROM node:20-alpine AS frontend-build
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ .
RUN npm run build

# ---------- Stage 2: 后端运行 ----------
FROM python:3.11-slim AS backend-runtime
WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    DATA_DIR=/app/data \
    ENCRYPTION_KEY_PATH=/app/data/.secret.key

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./backend/
COPY config/ ./config/
COPY --from=frontend-build /app/frontend/dist/ ./static/

# 非 root 运行；data/ 由 compose volume 挂载，需可写
RUN useradd -m -u 10001 appuser \
    && mkdir -p /app/data \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -fsS http://localhost:8000/health || exit 1

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
