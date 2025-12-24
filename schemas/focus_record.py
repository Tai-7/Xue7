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
    """实时视频分析请求（无需参数，使用默认摄像头）"""
    pass  # 不需要任何参数，使用默认摄像头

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

class BatchDeleteRequest(BaseModel):
    """批量删除请求"""
    record_ids: List[int]  # 要删除的记录ID列表

class BatchDeleteResponse(BaseModel):
    """批量删除响应"""
    deleted_count: int  # 成功删除的记录数
    failed_count: int  # 删除失败的记录数
    failed_record_ids: List[int]  # 删除失败的记录ID列表
    message: str  # 操作结果消息

class ExportRequest(BaseModel):
    """数据导出请求（可选，用于POST方式导出）"""
    record_type: Optional[RecordType] = None  # 记录类型筛选
    start_date: Optional[datetime] = None  # 开始日期
    end_date: Optional[datetime] = None  # 结束日期
    export_format: str = "csv"  # 导出格式：csv, excel, json