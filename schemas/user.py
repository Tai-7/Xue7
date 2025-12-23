from pydantic import BaseModel, ConfigDict
from datetime import datetime
from typing import Optional
from enum import Enum

class UserRole(str, Enum):
    student = "student"
    teacher = "teacher"
    admin = "admin"

class UserStatus(str, Enum):
    active = "active"
    suspended = "suspended"

class UserBase(BaseModel):
    username: str
    phone: str
    real_name: Optional[str] = None

class UserCreate(UserBase):
    password: str
    role: UserRole = UserRole.student
    target_class: Optional[str] = None  # 选择班级（教师和学生都需要）

class UserLogin(BaseModel):
    username: str
    password: str

class UserResponse(UserBase):
    model_config = ConfigDict(from_attributes=True)
    
    user_id: int
    role: UserRole
    status: UserStatus
    created_at: datetime

class Token(BaseModel):
    access_token: str
    token_type: str
    expires_in: int

class UserStatusUpdate(BaseModel):
    """更新用户状态的请求模型"""
    status: UserStatus