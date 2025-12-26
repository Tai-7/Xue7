from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from typing import Optional
import os

# 导入路由
from api.common.auth import router as auth_router
from api.admin import approval_router as admin_approval_router, user_router as admin_user_router
from api.teacher import approval_router as teacher_approval_router, class_router as teacher_class_router, record_router as teacher_record_router
from api.student import record_router as student_record_router, beautify_router as student_beautify_router, export_router as student_export_router, delete_router as student_delete_router, websocket_video_analysis

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    应用生命周期管理
    启动时和关闭时的处理逻辑
    """
    # 启动时：可以在这里初始化数据库连接等
    print("🚀 专注度分析系统启动中...")
    yield
    # 关闭时：清理资源
    print("🛑 专注度分析系统关闭中...")

app = FastAPI(
    title="专注度分析系统 API",
    description="学生、教师、管理员三端的专注度分析平台",
    version="1.0.0",
    lifespan=lifespan
)

# 配置CORS（跨域资源共享）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 开发阶段允许所有来源，生产环境应指定具体域名
    allow_credentials=True,
    allow_methods=["*"],  # 允许所有HTTP方法
    allow_headers=["*"],  # 允许所有请求头
)

# 注册路由
# 通用认证路由
app.include_router(auth_router, prefix="/api")

# 管理员路由
app.include_router(admin_approval_router, prefix="/api/admin")
app.include_router(admin_user_router, prefix="/api/admin")

# 教师路由
app.include_router(teacher_approval_router, prefix="/api/teacher")
app.include_router(teacher_class_router, prefix="/api/teacher")
app.include_router(teacher_record_router, prefix="/api/teacher")

# 学生路由
app.include_router(student_export_router, prefix="/api/student")
app.include_router(student_record_router, prefix="/api/student")
app.include_router(student_beautify_router, prefix="/api/student")
app.include_router(student_delete_router, prefix="/api/student")


# WebSocket路由
@app.websocket("/ws/video")
async def websocket_endpoint(websocket: WebSocket, token: Optional[str] = None):
    """
    WebSocket接口：接收前端视频流进行实时专注度分析
    
    连接方式: ws://host/ws/video?token=YOUR_JWT_TOKEN
    
    前端需要：
    1. 通过WebSocket连接到 ws://host/ws/video?token=YOUR_JWT_TOKEN
    2. 发送base64编码的图片帧（JSON格式）：{"type": "frame", "data": "base64_encoded_image"}
    3. 可以发送 {"type": "stop"} 来主动停止分析
    4. 接收分析结果：{"type": "analysis", "attention_score": 85.5, ...}
    5. 连接关闭时接收最终结果：{"type": "completed", "record_id": 123, ...}
    """
    await websocket_video_analysis(websocket, token)

# 原有的测试接口
@app.get("/", summary="API根路径")
async def root():
    return {
        "message": "专注度分析系统API运行中",
        "version": "1.0.0",
        "docs": "/docs",
        "endpoints": {
            "auth": {
                "login": "POST /api/auth/login",
                "login_json": "POST /api/auth/login/json",
                "register": "POST /api/auth/register",
                "me": "GET /api/auth/me",
                "refresh_token": "POST /api/auth/token/refresh"
            },
            "admin": {
                "approvals": "/api/admin/approvals",
                "users": "/api/admin/users"
            },
            "teacher": {
                "approvals": "/api/teacher/approvals",
                "classes": "/api/teacher/classes",
                "records": "/api/teacher/records"
            },
            "student": {
                "records": "/api/student/records",
                "beautify": "/api/student/beautify",
                "export": "/api/student/records/export",  # 更新导出路径
                "delete": "/api/student/records/{record_id}"  # 新增删除路径
            }
        }
    }

@app.get("/hello/{name}", summary="测试接口")
async def say_hello(name: str):
    """测试接口，用于验证API是否正常运行"""
    return {"message": f"Hello {name}"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)