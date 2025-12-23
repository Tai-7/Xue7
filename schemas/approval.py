from pydantic import BaseModel, ConfigDict
from datetime import datetime
from typing import Optional
from enum import Enum

class ApplyRole(str, Enum):
    student = "student"
    teacher = "teacher"

class ApprovalStatus(str, Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"

class ApprovalBase(BaseModel):
    applicant_username: str
    applicant_phone: str
    real_name: str
    apply_role: ApplyRole
    target_class: Optional[str] = None

class ApprovalCreate(ApprovalBase):
    password: str

class ApprovalResponse(ApprovalBase):
    model_config = ConfigDict(from_attributes=True)
    
    approval_id: int
    status: ApprovalStatus
    reviewed_at: Optional[datetime] = None
    reviewed_by: Optional[int] = None
    created_at: datetime
    notes: Optional[str] = None

class ApprovalReview(BaseModel):
    status: ApprovalStatus
    notes: Optional[str] = None