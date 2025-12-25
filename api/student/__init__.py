"""
学生模块路由
"""
from api.student.record import router as record_router
from api.student.websocket import websocket_video_analysis
from api.student.beautify import router as beautify_router
from api.student.export import router as export_router
from api.student.delete import router as delete_router 


__all__ = ["record_router", "beautify_router", "export_router", "delete_router", "websocket_video_analysis"]

