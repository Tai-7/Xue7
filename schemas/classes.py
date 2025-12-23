from pydantic import BaseModel, ConfigDict
from datetime import datetime
from typing import List, Optional
from enum import Enum

class ClassRole(str, Enum):
    teacher = "teacher"
    student = "student"

class ClassBase(BaseModel):
    class_name: str
    description: Optional[str] = None

class ClassCreate(ClassBase):
    pass

class ClassResponse(ClassBase):
    model_config = ConfigDict(from_attributes=True)
    
    class_id: str
    created_by: Optional[str] = None
    created_at: datetime

class ClassMemberBase(BaseModel):
    user_id: str
    role_in_class: ClassRole

class ClassMemberResponse(ClassMemberBase):
    model_config = ConfigDict(from_attributes=True)
    
    membership_id: str
    joined_at: datetime
    user_info: Optional[dict] = None  # 可嵌套用户基本信息