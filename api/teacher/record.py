"""
教师查看学生专注度记录相关接口
"""
from typing import Annotated, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from datetime import datetime
from decimal import Decimal

from api.deps import get_current_teacher
from core.database import get_db
from models.user import User
from models.focus_record import FocusRecord
from models.classes import Class, ClassMembership
from schemas.focus_record import (
    FocusRecordResponse, 
    AnalysisChartResponse,
    StatisticsSummary,
    ChartDataPoint
)

router = APIRouter(prefix="/records", tags=["教师-专注度记录"])


async def _get_teacher_class_id(db: AsyncSession, teacher_id: int) -> Optional[int]:
    """
    获取教师管理的班级ID
    
    Args:
        db: 数据库会话
        teacher_id: 教师用户ID
    
    Returns:
        班级ID，如果教师没有管理的班级则返回None
    """
    membership_result = await db.execute(
        select(ClassMembership.class_id)
        .where(
            and_(
                ClassMembership.user_id == teacher_id,
                ClassMembership.role_in_class == "teacher"
            )
        )
    )
    # scalar_one_or_none() 返回的是标量值（class_id本身），不是对象
    class_id = membership_result.scalar_one_or_none()
    return class_id


async def _get_class_student_ids(db: AsyncSession, class_id: int) -> List[int]:
    """
    获取班级中所有学生的用户ID列表
    
    Args:
        db: 数据库会话
        class_id: 班级ID
    
    Returns:
        学生用户ID列表
    """
    result = await db.execute(
        select(ClassMembership.user_id)
        .where(
            and_(
                ClassMembership.class_id == class_id,
                ClassMembership.role_in_class == "student"
            )
        )
    )
    # 使用 scalars().all() 直接获取标量值列表
    return list(result.scalars().all())


async def _verify_student_in_teacher_class(
    db: AsyncSession, 
    teacher_id: int, 
    student_id: int
) -> bool:
    """
    验证学生是否在教师管理的班级中
    
    Args:
        db: 数据库会话
        teacher_id: 教师用户ID
        student_id: 学生用户ID
    
    Returns:
        如果学生在教师管理的班级中返回True，否则返回False
    """
    # 获取教师管理的班级ID
    class_id = await _get_teacher_class_id(db, teacher_id)
    if not class_id:
        return False
    
    # 检查学生是否在该班级中
    result = await db.execute(
        select(ClassMembership)
        .where(
            and_(
                ClassMembership.class_id == class_id,
                ClassMembership.user_id == student_id,
                ClassMembership.role_in_class == "student"
            )
        )
    )
    return result.scalar_one_or_none() is not None


@router.get("", response_model=List[FocusRecordResponse], summary="获取学生专注度记录列表")
async def get_student_records(
    current_user: Annotated[User, Depends(get_current_teacher)],
    db: AsyncSession = Depends(get_db),
    student_id: Optional[int] = Query(None, description="学生ID筛选（根据用户ID查询）"),
    record_type: Optional[str] = Query(None, description="记录类型筛选: image, video, realtime_video"),
    start_date: Optional[datetime] = Query(None, description="开始日期"),
    end_date: Optional[datetime] = Query(None, description="结束日期"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(10, ge=1, le=100, description="每页数量")
):
    """
    获取学生专注度记录列表
    
    - **权限要求**: 教师
    - **权限验证**: 只能查看自己管理的班级的学生的记录
    - **功能说明**: 
      - 支持按学生ID（user_id）筛选
      - 支持按记录类型、日期范围筛选
      - 支持分页查询
      - 返回记录包含：file_url、专注度分数、类型、建议等
    - **注意**: 
      - 如果指定student_id，只返回该学生的记录（需验证权限）
      - 如果不指定student_id，返回教师管理的所有班级学生的记录
    """
    # 1. 获取教师管理的班级ID
    class_id = await _get_teacher_class_id(db, current_user.user_id)
    if not class_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="您还没有被分配到任何班级"
        )
    
    # 2. 构建查询条件
    if student_id:
        # 如果指定了student_id，验证该学生是否在教师管理的班级中
        if not await _verify_student_in_teacher_class(db, current_user.user_id, student_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"无权查看学生ID {student_id} 的记录，该学生不在您管理的班级中"
            )
        conditions = [FocusRecord.uploader_id == student_id]
    else:
        # 如果不指定student_id，查询教师管理的所有班级学生的记录
        student_ids = await _get_class_student_ids(db, class_id)
        if not student_ids:
            return []  # 班级中没有学生
        conditions = [FocusRecord.uploader_id.in_(student_ids)]
    
    # 按类型筛选
    if record_type:
        if record_type not in ['image', 'video', 'realtime_video']:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="记录类型无效，必须是: image, video, realtime_video"
            )
        conditions.append(FocusRecord.record_type == record_type)
    
    # 按日期范围筛选
    if start_date:
        conditions.append(FocusRecord.created_at >= start_date)
    if end_date:
        conditions.append(FocusRecord.created_at <= end_date)
    
    # 构建查询
    query = select(FocusRecord).where(and_(*conditions)).order_by(FocusRecord.created_at.desc())
    
    # 应用分页
    offset = (page - 1) * page_size
    query = query.offset(offset).limit(page_size)
    
    # 执行查询
    result = await db.execute(query)
    records = result.scalars().all()
    
    return [FocusRecordResponse.model_validate(record) for record in records]


@router.get("/{record_id}", response_model=FocusRecordResponse, summary="获取专注度记录详情")
async def get_record_detail(
    record_id: int,
    current_user: Annotated[User, Depends(get_current_teacher)],
    db: AsyncSession = Depends(get_db)
):
    """
    获取指定专注度记录的详细信息
    
    - **权限要求**: 教师
    - **权限验证**: 只能查看自己管理的班级的学生的记录
    - **返回内容**: 
      - file_url: 文件URL（图片/视频）
      - 专注度分数（avg, max, min）
      - 记录类型
      - analysis_data: 详细分析结果（包含建议）
    """
    # 1. 查询记录
    result = await db.execute(
        select(FocusRecord).where(FocusRecord.record_id == record_id)
    )
    record = result.scalar_one_or_none()
    
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"记录不存在 (record_id: {record_id})"
        )
    
    # 2. 验证记录的上传者是否在教师管理的班级中
    if not await _verify_student_in_teacher_class(db, current_user.user_id, record.uploader_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"无权查看该记录，记录的上传者不在您管理的班级中"
        )
    
    # 3. 返回完整的记录信息
    return FocusRecordResponse.model_validate(record)


@router.get("/statistics/summary", response_model=StatisticsSummary, summary="获取专注度统计摘要")
async def get_focus_statistics(
    current_user: Annotated[User, Depends(get_current_teacher)],
    db: AsyncSession = Depends(get_db),
    student_id: Optional[int] = Query(None, description="学生ID筛选"),
    record_type: Optional[str] = Query(None, description="记录类型筛选: image, video, realtime_video"),
    start_date: Optional[datetime] = Query(None, description="开始日期"),
    end_date: Optional[datetime] = Query(None, description="结束日期")
):
    """
    获取专注度统计摘要
    
    - **权限要求**: 教师
    - **功能说明**: 
      - 返回平均专注度、最高专注度、最低专注度等统计信息
      - 可以按学生、记录类型、日期范围筛选
      - 包含记录类型分布
    """
    # 1. 获取教师管理的班级ID
    class_id = await _get_teacher_class_id(db, current_user.user_id)
    if not class_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="您还没有被分配到任何班级"
        )
    
    # 2. 构建查询条件
    if student_id:
        # 如果指定了student_id，验证该学生是否在教师管理的班级中
        if not await _verify_student_in_teacher_class(db, current_user.user_id, student_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"无权查看学生ID {student_id} 的记录，该学生不在您管理的班级中"
            )
        conditions = [FocusRecord.uploader_id == student_id]
    else:
        # 如果不指定student_id，查询教师管理的所有班级学生的记录
        student_ids = await _get_class_student_ids(db, class_id)
        if not student_ids:
            return StatisticsSummary(
                avg_focus_score=None,
                max_focus_score=None,
                min_focus_score=None,
                total_records=0,
                record_type_distribution={},
                date_range={"start": start_date, "end": end_date} if start_date or end_date else None
            )
        conditions = [FocusRecord.uploader_id.in_(student_ids)]
    
    # 按类型筛选
    if record_type:
        if record_type not in ['image', 'video', 'realtime_video']:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="记录类型无效，必须是: image, video, realtime_video"
            )
        conditions.append(FocusRecord.record_type == record_type)
    
    # 按日期范围筛选
    if start_date:
        conditions.append(FocusRecord.created_at >= start_date)
    if end_date:
        conditions.append(FocusRecord.created_at <= end_date)
    
    # 3. 查询所有符合条件的记录
    query = select(FocusRecord).where(and_(*conditions))
    result = await db.execute(query)
    records = result.scalars().all()
    
    if not records:
        return StatisticsSummary(
            avg_focus_score=None,
            max_focus_score=None,
            min_focus_score=None,
            total_records=0,
            record_type_distribution={},
            date_range={"start": start_date, "end": end_date} if start_date or end_date else None
        )
    
    # 4. 计算统计信息
    scores = [r.avg_focus_score for r in records if r.avg_focus_score is not None]
    max_scores = [r.max_focus_score for r in records if r.max_focus_score is not None]
    min_scores = [r.min_focus_score for r in records if r.min_focus_score is not None]
    
    avg_focus_score = Decimal(sum(scores) / len(scores)) if scores else None
    max_focus_score = max(max_scores) if max_scores else None
    min_focus_score = min(min_scores) if min_scores else None
    
    # 5. 统计记录类型分布
    record_type_distribution = {}
    for record in records:
        record_type = record.record_type.value if hasattr(record.record_type, 'value') else str(record.record_type)
        record_type_distribution[record_type] = record_type_distribution.get(record_type, 0) + 1
    
    # 6. 构建日期范围
    date_range = None
    if start_date or end_date:
        date_range = {
            "start": start_date,
            "end": end_date
        }
    
    return StatisticsSummary(
        avg_focus_score=avg_focus_score,
        max_focus_score=max_focus_score,
        min_focus_score=min_focus_score,
        total_records=len(records),
        record_type_distribution=record_type_distribution,
        date_range=date_range
    )


@router.get("/analysis/chart", response_model=AnalysisChartResponse, summary="获取学生专注度数据分析图表")
async def get_student_analysis_chart(
    current_user: Annotated[User, Depends(get_current_teacher)],
    db: AsyncSession = Depends(get_db),
    student_id: int = Query(..., description="学生ID（根据用户ID查询，必填）"),
    start_date: Optional[datetime] = Query(None, description="开始日期"),
    end_date: Optional[datetime] = Query(None, description="结束日期"),
    record_type: Optional[str] = Query(None, description="记录类型筛选: image, video, realtime_video")
):
    """
    获取学生专注度数据分析图表
    
    - **权限要求**: 教师
    - **权限验证**: 只能查看自己管理的班级的学生的记录
    - **功能说明**: 
      - 根据学生ID查询该学生的专注度数据分析图表
      - 返回图表数据点列表（用于绘制折线图、柱状图等）
      - 包含统计摘要和基于数据的改进建议
      - 可以按日期范围和记录类型筛选
      - 支持趋势分析（上升/下降趋势）
    - **参数说明**:
      - student_id: 必填，要查询的学生ID（user_id）
    - **返回内容**:
      - chart_data: 图表数据点列表（日期、分数、类型）
      - statistics: 统计摘要
      - suggestions: 基于数据的改进建议
      - trend_analysis: 趋势分析结果
    """
    # 1. 验证student_id是否在教师管理的班级中
    if not await _verify_student_in_teacher_class(db, current_user.user_id, student_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"无权查看学生ID {student_id} 的记录，该学生不在您管理的班级中"
        )
    
    # 2. 构建查询条件
    conditions = [FocusRecord.uploader_id == student_id]
    
    # 按类型筛选
    if record_type:
        if record_type not in ['image', 'video', 'realtime_video']:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="记录类型无效，必须是: image, video, realtime_video"
            )
        conditions.append(FocusRecord.record_type == record_type)
    
    # 按日期范围筛选
    if start_date:
        conditions.append(FocusRecord.created_at >= start_date)
    if end_date:
        conditions.append(FocusRecord.created_at <= end_date)
    
    # 3. 查询该学生的所有记录（按日期排序）
    query = select(FocusRecord).where(and_(*conditions)).order_by(FocusRecord.created_at.asc())
    result = await db.execute(query)
    records = result.scalars().all()
    
    if not records:
        # 返回空数据
        return AnalysisChartResponse(
            chart_data=[],
            statistics=StatisticsSummary(
                avg_focus_score=None,
                max_focus_score=None,
                min_focus_score=None,
                total_records=0,
                record_type_distribution={},
                date_range={"start": start_date, "end": end_date} if start_date or end_date else None
            ),
            suggestions=["该学生暂无专注度记录数据"],
            trend_analysis=None
        )
    
    # 4. 生成图表数据点
    chart_data = []
    for record in records:
        if record.avg_focus_score is not None:
            record_type_enum = record.record_type.value if hasattr(record.record_type, 'value') else str(record.record_type)
            chart_data.append(ChartDataPoint(
                date=record.created_at,
                avg_focus_score=record.avg_focus_score,
                record_type=record_type_enum,
                record_id=record.record_id
            ))
    
    # 5. 计算统计摘要（复用get_focus_statistics的逻辑）
    scores = [r.avg_focus_score for r in records if r.avg_focus_score is not None]
    max_scores = [r.max_focus_score for r in records if r.max_focus_score is not None]
    min_scores = [r.min_focus_score for r in records if r.min_focus_score is not None]
    
    avg_focus_score = Decimal(sum(scores) / len(scores)) if scores else None
    max_focus_score = max(max_scores) if max_scores else None
    min_focus_score = min(min_scores) if min_scores else None
    
    # 统计记录类型分布
    record_type_distribution = {}
    for record in records:
        record_type_str = record.record_type.value if hasattr(record.record_type, 'value') else str(record.record_type)
        record_type_distribution[record_type_str] = record_type_distribution.get(record_type_str, 0) + 1
    
    date_range = None
    if start_date or end_date:
        date_range = {"start": start_date, "end": end_date}
    
    statistics = StatisticsSummary(
        avg_focus_score=avg_focus_score,
        max_focus_score=max_focus_score,
        min_focus_score=min_focus_score,
        total_records=len(records),
        record_type_distribution=record_type_distribution,
        date_range=date_range
    )
    
    # 6. 趋势分析
    trend_analysis = None
    if len(chart_data) >= 2:
        # 计算最近一半数据与前半部分数据的平均分对比
        mid_point = len(chart_data) // 2
        first_half_scores = [point.avg_focus_score for point in chart_data[:mid_point]]
        second_half_scores = [point.avg_focus_score for point in chart_data[mid_point:]]
        
        if first_half_scores and second_half_scores:
            first_avg = sum(first_half_scores) / len(first_half_scores)
            second_avg = sum(second_half_scores) / len(second_half_scores)
            trend = "上升" if second_avg > first_avg else "下降" if second_avg < first_avg else "稳定"
            change_percent = abs((second_avg - first_avg) / first_avg * 100) if first_avg > 0 else 0
            
            trend_analysis = {
                "trend": trend,
                "change_percent": round(float(change_percent), 2),
                "first_half_avg": round(float(first_avg), 2),
                "second_half_avg": round(float(second_avg), 2)
            }
    
    # 7. 生成改进建议
    suggestions = []
    if avg_focus_score:
        if avg_focus_score < Decimal('60'):
            suggestions.append("该学生平均专注度较低，建议关注学习状态")
            suggestions.append("建议与学生沟通，了解学习困难，提供针对性帮助")
        elif avg_focus_score < Decimal('80'):
            suggestions.append("该学生专注度有提升空间，建议加强学习指导")
            suggestions.append("可以建议学生使用番茄工作法，提高学习效率")
        else:
            suggestions.append("该学生专注度良好，继续保持")
        
        if trend_analysis:
            if trend_analysis["trend"] == "下降":
                suggestions.append(f"该学生最近专注度呈下降趋势（下降{trend_analysis['change_percent']:.1f}%），建议及时关注")
            elif trend_analysis["trend"] == "上升":
                suggestions.append(f"该学生专注度呈上升趋势（提升{trend_analysis['change_percent']:.1f}%），表现良好")
    else:
        suggestions.append("暂无有效的专注度数据")
    
    return AnalysisChartResponse(
        chart_data=chart_data,
        statistics=statistics,
        suggestions=suggestions,
        trend_analysis=trend_analysis
    )
