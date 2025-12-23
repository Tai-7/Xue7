from pydantic import BaseModel, ConfigDict
from datetime import datetime
from typing import Optional, List, Any
from decimal import Decimal
from enum import Enum

class RecordType(str, Enum):
    image = "image"
    video = "video"
    realtime_video = "realtime_video"

class UploaderRole(str, Enum):
    student = "student"
    teacher = "teacher"

class FocusRecordBase(BaseModel):
    record_type: RecordType
    file_url: Optional[str] = None

class FocusRecordCreate(FocusRecordBase):
    uploader_role: UploaderRole

class FocusRecordResponse(FocusRecordBase):
    model_config = ConfigDict(from_attributes=True)
    
    record_id: str
    uploader_id: str
    uploader_role: UploaderRole
    avg_focus_score: Optional[Decimal] = None
    max_focus_score: Optional[Decimal] = None
    min_focus_score: Optional[Decimal] = None
    duration_seconds: Optional[int] = None
    analysis_data: Optional[dict] = None
    created_at: datetime

class AnalysisRequest(BaseModel):
    # 调用算法模型的请求格式
    image_data: Optional[str] = None  # base64编码
    video_url: Optional[str] = None
    user_id: str
    record_type: RecordType