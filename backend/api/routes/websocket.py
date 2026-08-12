"""
WebSocket 路由模块
处理实时辩论任务的 WebSocket 连接
"""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

router = APIRouter()


# WebSocket 连接管理器已在 tasks.py 中定义
# 此文件预留用于独立的 WebSocket 路由扩展
