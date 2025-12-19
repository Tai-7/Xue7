"""
教师模块路由
"""
from api.teacher.approval import router as approval_router
from api.teacher.classes import router as class_router
from api.teacher.record import router as record_router

__all__ = ["approval_router", "class_router", "record_router"]

