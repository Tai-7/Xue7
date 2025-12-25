"""
项目核心配置文件
使用 pydantic-settings 管理环境变量，提供类型安全和验证。
所有配置应通过此文件获取，避免直接使用 os.getenv()。
"""

import os
from typing import Optional, List
from pydantic_settings import BaseSettings
from pydantic import AnyHttpUrl, validator
from dotenv import load_dotenv

# 加载 .env 文件到环境变量
load_dotenv()


class Settings(BaseSettings):
    """应用设置，所有字段都有类型提示和默认值"""

    # ====== 应用基础信息 ======
    APP_NAME: str = "专注度分析系统"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = os.getenv("DEBUG", "False").lower() == "true"
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development")  # development, testing, production

    # ====== 数据库配置 (对应您的阿里云RDS) ======
    DB_HOST: str = os.getenv("DB_HOST", "localhost")
    DB_PORT: int = int(os.getenv("DB_PORT", 3306))
    DB_USER: str = os.getenv("DB_USER", "root")
    DB_PASSWORD: str = os.getenv("DB_PASSWORD", "")
    DB_NAME: str = os.getenv("DB_NAME", "studyCodeFromZero")
    DB_POOL_SIZE: int = int(os.getenv("DB_POOL_SIZE", 5))  # 连接池大小
    DB_MAX_OVERFLOW: int = int(os.getenv("DB_MAX_OVERFLOW", 10))
    DB_POOL_RECYCLE: int = int(os.getenv("DB_POOL_RECYCLE", 3600))  # 连接回收时间（秒）

    # ====== 安全与认证配置 ======
    SECRET_KEY: str = os.getenv("SECRET_KEY", "your-secret-key-change-this-in-production")
    ALGORITHM: str = os.getenv("ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 30))

    # ====== CORS (跨域资源共享) 配置 ======
    # 前端应用运行的地址
    BACKEND_CORS_ORIGINS: List[AnyHttpUrl] = [
        "http://localhost:8000"
    ]

    @validator("BACKEND_CORS_ORIGINS", pre=True)
    def assemble_cors_origins(cls, v: str | List[str]) -> List[str] | str:
        """将字符串格式的CORS地址转换为列表"""
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",")]
        elif isinstance(v, list):
            return v
        return v

    # ====== 文件上传配置 ======
    MAX_UPLOAD_SIZE: int = int(os.getenv("MAX_UPLOAD_SIZE", 104857600))  # 默认100MB
    UPLOAD_DIR: str = os.getenv("UPLOAD_DIR", "./uploads")
    # 视频保存路径
    VIDEO_SAVE_DIR: str = os.getenv("VIDEO_SAVE_DIR", r"E:\大学\大学作业\大三上\智能软件\Video")
    # 允许的文件MIME类型
    ALLOWED_IMAGE_TYPES: List[str] = ["image/jpeg", "image/png", "image/gif"]
    ALLOWED_VIDEO_TYPES: List[str] = ["video/mp4", "video/avi", "video/mov", "video/quicktime"]

    # ====== Redis 配置（用于美颜参数热更新） ======
    REDIS_HOST: str = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", 6379))
    REDIS_PASSWORD: str = os.getenv("REDIS_PASSWORD", "123456")
    REDIS_DB: int = int(os.getenv("REDIS_DB", 0))

    # ====== 算法模型服务配置（未来与您队友的算法集成） ======
    MODEL_SERVICE_URL: str = os.getenv("MODEL_SERVICE_URL", "http://localhost:5001")
    MODEL_API_TIMEOUT: int = int(os.getenv("MODEL_API_TIMEOUT", 30))

    # ====== 计算属性（根据上面的配置动态生成） ======
    @property
    def DATABASE_URL(self) -> str:
        """构建异步MySQL数据库连接URL"""
        # 注意：如果密码包含特殊字符（如 @, #），可能需要先进行URL编码
        return f"mysql+aiomysql://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}?charset=utf8mb4"

    @property
    def DATABASE_URL_SYNC(self) -> str:
        """构建同步MySQL数据库连接URL（用于脚本、迁移工具）"""
        return f"mysql+pymysql://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}?charset=utf8mb4"

    @property
    def UPLOAD_PATH(self) -> str:
        """获取完整的文件上传目录路径"""
        return os.path.abspath(self.UPLOAD_DIR)
    
    @property
    def VIDEO_SAVE_PATH(self) -> str:
        """获取完整的视频保存目录路径"""
        return os.path.abspath(self.VIDEO_SAVE_DIR)

    class Config:
        # 环境变量文件路径（可选，dotenv已加载）
        env_file = ".env"
        env_file_encoding = "utf-8"
        # 允许在字段名中使用下划线
        case_sensitive = False


# 创建全局配置实例
settings = Settings()