"""
管理员模块路由
"""
from api.admin.approval import router as approval_router
from api.admin.user import router as user_router

__all__ = ["approval_router", "user_router"]

