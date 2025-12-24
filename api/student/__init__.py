"""
学生模块路由
"""
from api.student.record import router as record_router
from api.student.websocket import websocket_video_analysis

__all__ = ["record_router"]

