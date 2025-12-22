from pydantic import BaseModel, ConfigDict
from datetime import datetime
from typing import Optional, List, Any, Dict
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
    
    record_id: int
    uploader_id: int
    uploader_role: UploaderRole
    avg_focus_score: Optional[Decimal] = None
    max_focus_score: Optional[Decimal] = None
    min_focus_score: Optional[Decimal] = None
    duration_seconds: Optional[int] = None
    analysis_data: Optional[Dict[str, Any]] = None  # 详细分析结果JSON，包含建议等
    created_at: datetime

class RealtimeVideoAnalysisRequest(BaseModel):
    """实时视频分析请求"""
    video_data: str  # base64编码的视频帧数据或视频URL
    duration_seconds: Optional[int] = None  # 视频时长（秒）

class AlgorithmAnalysisResponse(BaseModel):
    """算法接口返回的分析结果"""
    avg_focus_score: Decimal  # 平均专注度分数
    max_focus_score: Optional[Decimal] = None  # 最高专注度分数（视频/实时视频）
    min_focus_score: Optional[Decimal] = None  # 最低专注度分数（视频/实时视频）
    duration_seconds: Optional[int] = None  # 时长（视频/实时视频）
    analysis_data: Dict[str, Any]  # 详细分析结果，包含建议等
    suggestions: Optional[List[str]] = None  # 专注度改进建议

class StatisticsSummary(BaseModel):
    """统计摘要"""
    avg_focus_score: Optional[Decimal] = None  # 平均专注度
    max_focus_score: Optional[Decimal] = None  # 最高专注度
    min_focus_score: Optional[Decimal] = None  # 最低专注度
    total_records: int  # 总记录数
    record_type_distribution: Dict[str, int]  # 记录类型分布
    date_range: Optional[Dict[str, datetime]] = None  # 日期范围

class ChartDataPoint(BaseModel):
    """图表数据点"""
    date: datetime
    avg_focus_score: Decimal
    record_type: RecordType
    record_id: int

class AnalysisChartResponse(BaseModel):
    """数据分析图表响应"""
    chart_data: List[ChartDataPoint]  # 图表数据点列表
    statistics: StatisticsSummary  # 统计摘要
    suggestions: List[str]  # 基于数据的改进建议
    trend_analysis: Optional[Dict[str, Any]] = None  # 趋势分析（如：上升/下降趋势）