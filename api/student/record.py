"""
学生专注度记录相关接口
"""
import os
import uuid
from typing import Annotated, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File, Response
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from datetime import datetime
from decimal import Decimal

from api.deps import get_current_student
from core.database import get_db
from core.config import settings
from models.user import User
from models.focus_record import FocusRecord
from schemas.focus_record import (
    FocusRecordResponse, 
    RealtimeVideoAnalysisRequest,
    AlgorithmAnalysisResponse,
    AnalysisChartResponse,
    StatisticsSummary,
    ChartDataPoint,
    BatchDeleteRequest,
    BatchDeleteResponse,
    ExportRequest
)
from schemas.llm_config import LLMAnalysisConfig, LLMAnalysisConfigResponse
from core.redis_client import set_llm_analysis_enabled, get_llm_analysis_enabled
from services.video_processor import VideoProcessor

router = APIRouter(prefix="/records", tags=["学生-专注度记录"])


@router.post("/upload/image", response_model=FocusRecordResponse, status_code=status.HTTP_201_CREATED, summary="上传图片并分析专注度")
async def upload_image_for_analysis(
    current_user: Annotated[User, Depends(get_current_student)],
    db: AsyncSession = Depends(get_db),
    file: UploadFile = File(..., description="图片文件（支持 jpg, png, jpeg 等格式）")
):
    """
    上传图片并分析专注度
    
    - **权限要求**: 学生
    - **功能说明**: 
      - 学生上传图片文件进行专注度分析
      - 支持常见图片格式（jpg, png, jpeg 等）
      - 上传后调用算法接口进行专注度分析
      - 分析结果（分数、建议）保存到数据库
      - 图片文件将上传到阿里云OSS（后续实现）
    - **流程**:
      1. 验证文件类型和大小
      2. 上传文件到OSS（获取file_url）
      3. 调用算法接口分析图片专注度
      4. 保存分析结果到数据库（avg_focus_score, analysis_data）
      5. 注意：图片类型不需要max_focus_score和min_focus_score
    - **返回**: 包含file_url、avg_focus_score、analysis_data（含建议）的记录信息
    """
    # TODO: 实现上传和分析逻辑
    # 1. 验证文件类型（图片格式）
    # 2. 上传到OSS，获取file_url
    # 3. 调用算法接口：POST /algorithm/analyze/image，传入file_url或base64数据
    # 4. 接收算法返回的AlgorithmAnalysisResponse
    # 5. 创建FocusRecord记录，保存到数据库
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="功能待实现")


@router.post("/upload/video", response_model=FocusRecordResponse, status_code=status.HTTP_201_CREATED, summary="上传视频并分析专注度")
async def upload_video_for_analysis(
    current_user: Annotated[User, Depends(get_current_student)],
    db: AsyncSession = Depends(get_db),
    file: UploadFile = File(..., description="视频文件（支持 mp4, avi, mov 等格式）")
):
    """
    上传视频并分析专注度
    
    - **权限要求**: 学生
    - **功能说明**: 
      - 学生上传视频文件进行专注度分析
      - 支持常见视频格式（mp4, avi, mov 等）
      - 上传后调用算法接口进行专注度分析
      - 分析结果（平均、最高、最低分数、建议）保存到数据库
      - 处理后的视频保存到本地指定路径
    - **流程**:
      1. 验证文件类型和大小
      2. 保存上传的视频到临时文件
      3. 调用算法接口分析视频专注度（生成带可视化的视频）
      4. 保存分析结果到数据库（avg_focus_score, max_focus_score, min_focus_score, duration_seconds, analysis_data）
      5. 保存处理后的视频到指定路径
    - **返回**: 包含file_url、专注度分数、时长、analysis_data（含建议）的记录信息
    """
    # 1. 验证文件类型
    if file.content_type not in settings.ALLOWED_VIDEO_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"不支持的文件类型: {file.content_type}。支持的类型: {', '.join(settings.ALLOWED_VIDEO_TYPES)}"
        )
    
    # 2. 验证文件大小
    file_content = await file.read()
    if len(file_content) > settings.MAX_UPLOAD_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"文件大小超过限制: {settings.MAX_UPLOAD_SIZE / 1024 / 1024}MB"
        )
    
    # 3. 创建临时文件保存上传的视频
    import tempfile
    with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as tmp_file:
        tmp_file.write(file_content)
        tmp_input_path = tmp_file.name
    
    # 4. 生成输出文件名
    video_save_dir = settings.VIDEO_SAVE_PATH
    os.makedirs(video_save_dir, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    unique_id = str(uuid.uuid4())[:8]
    output_filename = f"video_{current_user.user_id}_{timestamp}_{unique_id}.mp4"
    output_video_path = os.path.join(video_save_dir, output_filename)
    
    try:
        
        # 5. 处理视频
        processor = VideoProcessor()
        result = processor.process_video(
            input_video_path=tmp_input_path,
            output_video_path=output_video_path,
            skip_initial_seconds=2.0  # 跳过前2秒的100分数据
        )
        
        # 6. 生成file_url（使用相对路径或完整路径，后续可改为OSS URL）
        file_url = output_video_path  # 暂时使用本地路径，后续可改为OSS URL
        
        # 7. 生成建议
        suggestions = []
        if result['avg_focus_score'] < Decimal('60'):
            suggestions.append("平均专注度较低，建议调整学习环境，减少干扰因素")
        elif result['avg_focus_score'] < Decimal('80'):
            suggestions.append("专注度有提升空间，建议保持良好坐姿，定期休息")
        else:
            suggestions.append("专注度良好，继续保持")
        
        # 8. 构建analysis_data
        analysis_data = result['analysis_data']
        analysis_data['suggestions'] = suggestions
        
        # 9. 创建数据库记录
        focus_record = FocusRecord(
            uploader_id=current_user.user_id,
            uploader_role='student',
            record_type='video',
            file_url=file_url,
            avg_focus_score=result['avg_focus_score'],
            max_focus_score=result['max_focus_score'],
            min_focus_score=result['min_focus_score'],
            duration_seconds=result['duration_seconds'],
            analysis_data=analysis_data
        )
        
        db.add(focus_record)
        await db.commit()
        await db.refresh(focus_record)
        
        return FocusRecordResponse.model_validate(focus_record)
    
    except Exception as e:
        # 如果出错，删除已创建的文件
        if os.path.exists(output_video_path):
            try:
                os.remove(output_video_path)
            except:
                pass
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"视频处理失败: {str(e)}"
        )
    
    finally:
        # 删除临时文件
        if os.path.exists(tmp_input_path):
            try:
                os.remove(tmp_input_path)
            except:
                pass


@router.post("/analyze/realtime", response_model=FocusRecordResponse, status_code=status.HTTP_201_CREATED, summary="实时视频专注度分析（已废弃，请使用WebSocket接口）")
async def analyze_realtime_video(
    current_user: Annotated[User, Depends(get_current_student)],
    db: AsyncSession = Depends(get_db)
):
    """
    ⚠️ **此接口已废弃**，请使用 WebSocket 接口：`ws://host/ws/video?token=YOUR_JWT_TOKEN`
    
    实时视频专注度分析（从服务器端本地摄像头捕获，显示窗口）
    
    - **注意**: 此接口会在服务器端打开摄像头，无法采集学生端的画面
    - **推荐**: 请使用 WebSocket 接口 `/ws/video`，前端采集视频流并发送给后端
    
    - **权限要求**: 学生
    - **功能说明**: 
      - 从服务器端本地摄像头（默认第一个摄像头）实时捕获视频流进行专注度分析
      - 打开窗口显示实时处理画面（摄像头画面+人脸识别+分数+参数）
      - 实时处理每一帧，计算专注度分数并显示在画面上
      - 通过UDP协议发送眼球追踪数据（算法内部实现）
      - 用户关闭窗口时，保存处理后的视频到指定路径
      - 保存分析结果到数据库
    - **流程**:
      1. 打开服务器端默认摄像头（索引0）
      2. 实时处理每一帧，在窗口显示处理后的画面
      3. 用户关闭窗口（按'q'键或直接关闭窗口）时结束录制
      4. 保存处理后的视频到指定路径
      5. 保存分析结果到数据库（avg_focus_score, max_focus_score, min_focus_score, duration_seconds, analysis_data）
    - **返回**: 包含file_url、专注度分数、时长、analysis_data（含建议）的记录信息
    """
    # 1. 生成输出文件名
    video_save_dir = settings.VIDEO_SAVE_PATH
    os.makedirs(video_save_dir, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    unique_id = str(uuid.uuid4())[:8]
    output_filename = f"realtime_{current_user.user_id}_{timestamp}_{unique_id}.mp4"
    output_video_path = os.path.join(video_save_dir, output_filename)
    
    try:
        # 2. 处理实时摄像头视频（显示窗口）
        # 注意：由于OpenCV的摄像头捕获和窗口显示是阻塞的，我们需要在线程中执行
        import asyncio
        import concurrent.futures
        
        processor = VideoProcessor()
        
        # 在线程池中执行摄像头捕获和处理（避免阻塞异步事件循环）
        loop = asyncio.get_event_loop()
        with concurrent.futures.ThreadPoolExecutor() as executor:
            result = await loop.run_in_executor(
                executor,
                processor.process_realtime_camera_with_window,
                output_video_path,
                0,  # 默认使用第一个摄像头
                2.0  # 跳过前2秒的100分数据
            )
        
        # 3. 生成file_url
        file_url = output_video_path  # 暂时使用本地路径，后续可改为OSS URL
        
        # 4. 生成建议
        suggestions = []
        if result['avg_focus_score'] < Decimal('60'):
            suggestions.append("平均专注度较低，建议调整学习环境，减少干扰因素")
        elif result['avg_focus_score'] < Decimal('80'):
            suggestions.append("专注度有提升空间，建议保持良好坐姿，定期休息")
        else:
            suggestions.append("专注度良好，继续保持")
        
        # 5. 构建analysis_data
        analysis_data = result['analysis_data']
        analysis_data['suggestions'] = suggestions
        
        # 6. 创建数据库记录
        focus_record = FocusRecord(
            uploader_id=current_user.user_id,
            uploader_role='student',
            record_type='realtime_video',
            file_url=file_url,
            avg_focus_score=result['avg_focus_score'],
            max_focus_score=result['max_focus_score'],
            min_focus_score=result['min_focus_score'],
            duration_seconds=result['duration_seconds'],
            analysis_data=analysis_data
        )
        
        db.add(focus_record)
        await db.commit()
        await db.refresh(focus_record)
        
        return FocusRecordResponse.model_validate(focus_record)
    
    except RuntimeError as e:
        # 摄像头相关错误
        error_msg = str(e)
        if "无法打开摄像头" in error_msg:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="无法打开摄像头（默认索引0）。请检查摄像头是否已连接并可用。"
            )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"实时视频处理失败: {error_msg}"
        )
    except Exception as e:
        # 如果出错，删除已创建的文件
        if os.path.exists(output_video_path):
            try:
                os.remove(output_video_path)
            except:
                pass
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"实时视频处理失败: {str(e)}"
        )


@router.get("", response_model=List[FocusRecordResponse], summary="获取我的专注度记录列表")
async def get_my_records(
    current_user: Annotated[User, Depends(get_current_student)],
    db: AsyncSession = Depends(get_db),
    record_type: Optional[str] = Query(None, description="记录类型筛选: image, video, realtime_video"),
    start_date: Optional[datetime] = Query(None, description="开始日期"),
    end_date: Optional[datetime] = Query(None, description="结束日期"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(10, ge=1, le=100, description="每页数量")
):
    """
    获取当前学生的专注度记录列表
    
    - **权限要求**: 学生
    - **功能说明**: 
      - 学生只能查看自己的专注度记录
      - 支持按类型、日期范围筛选
      - 支持分页查询
      - 按创建时间倒序排列
    """
    # 构建查询条件
    conditions = [FocusRecord.uploader_id == current_user.user_id]
    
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


@router.get("/statistics/summary", response_model=StatisticsSummary, summary="获取我的专注度统计摘要")
async def get_my_focus_statistics(
    current_user: Annotated[User, Depends(get_current_student)],
    db: AsyncSession = Depends(get_db),
    start_date: Optional[datetime] = Query(None, description="开始日期"),
    end_date: Optional[datetime] = Query(None, description="结束日期")
):
    """
    获取当前学生的专注度统计摘要
    
    - **权限要求**: 学生
    - **功能说明**: 
      - 返回平均专注度、最高专注度、最低专注度等统计信息
      - 可以按日期范围筛选
      - 包含记录类型分布
    """
    # 构建查询条件
    conditions = [FocusRecord.uploader_id == current_user.user_id]
    
    # 按日期范围筛选
    if start_date:
        conditions.append(FocusRecord.created_at >= start_date)
    if end_date:
        conditions.append(FocusRecord.created_at <= end_date)
    
    # 查询所有记录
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
    
    # 计算统计信息
    scores = [r.avg_focus_score for r in records if r.avg_focus_score is not None]
    max_scores = [r.max_focus_score for r in records if r.max_focus_score is not None]
    min_scores = [r.min_focus_score for r in records if r.min_focus_score is not None]
    
    avg_focus_score = Decimal(sum(scores) / len(scores)) if scores else None
    max_focus_score = max(max_scores) if max_scores else None
    min_focus_score = min(min_scores) if min_scores else None
    
    # 统计记录类型分布
    record_type_distribution = {}
    for record in records:
        record_type = record.record_type.value if hasattr(record.record_type, 'value') else str(record.record_type)
        record_type_distribution[record_type] = record_type_distribution.get(record_type, 0) + 1
    
    # 构建日期范围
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


@router.get("/analysis/chart", response_model=AnalysisChartResponse, summary="获取我的专注度数据分析图表")
async def get_my_analysis_chart(
    current_user: Annotated[User, Depends(get_current_student)],
    db: AsyncSession = Depends(get_db),
    start_date: Optional[datetime] = Query(None, description="开始日期"),
    end_date: Optional[datetime] = Query(None, description="结束日期"),
    record_type: Optional[str] = Query(None, description="记录类型筛选: image, video, realtime_video")
):
    """
    获取当前学生的专注度数据分析图表
    
    - **权限要求**: 学生
    - **功能说明**: 
      - 返回图表数据点列表（用于绘制折线图、柱状图等）
      - 包含统计摘要和基于数据的改进建议
      - 可以按日期范围和记录类型筛选
      - 支持趋势分析（上升/下降趋势）
    - **返回内容**:
      - chart_data: 图表数据点列表（日期、分数、类型）
      - statistics: 统计摘要
      - suggestions: 基于数据的改进建议
      - trend_analysis: 趋势分析结果
    """
    # 构建查询条件
    conditions = [FocusRecord.uploader_id == current_user.user_id]
    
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
    
    # 查询所有记录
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
            suggestions=["暂无数据，请先上传专注度记录"],
            trend_analysis=None
        )
    
    # 生成图表数据点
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
    
    # 计算统计摘要（复用get_my_focus_statistics的逻辑）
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
    
    # 趋势分析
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
    
    # 生成改进建议
    suggestions = []
    if avg_focus_score:
        if avg_focus_score < Decimal('60'):
            suggestions.append("平均专注度较低，建议调整学习环境，减少干扰因素")
            suggestions.append("建议制定学习计划，保持规律的学习时间")
        elif avg_focus_score < Decimal('80'):
            suggestions.append("专注度有提升空间，建议保持良好坐姿，定期休息")
            suggestions.append("可以尝试使用番茄工作法，提高学习效率")
        else:
            suggestions.append("专注度良好，继续保持")
        
        if trend_analysis:
            if trend_analysis["trend"] == "下降":
                suggestions.append(f"最近专注度呈下降趋势（下降{trend_analysis['change_percent']:.1f}%），建议检查学习状态")
            elif trend_analysis["trend"] == "上升":
                suggestions.append(f"专注度呈上升趋势（提升{trend_analysis['change_percent']:.1f}%），继续保持")
    else:
        suggestions.append("暂无有效的专注度数据，请上传更多记录")
    
    return AnalysisChartResponse(
        chart_data=chart_data,
        statistics=statistics,
        suggestions=suggestions,
        trend_analysis=trend_analysis
    )


# @router.get("/export", summary="导出专注度记录数据")
# async def export_records(
#     current_user: Annotated[User, Depends(get_current_student)],
#     db: AsyncSession = Depends(get_db),
#     record_type: Optional[str] = Query(None, description="记录类型筛选: image, video, realtime_video"),
#     start_date: Optional[datetime] = Query(None, description="开始日期"),
#     end_date: Optional[datetime] = Query(None, description="结束日期"),
#     export_format: str = Query("csv", description="导出格式: csv, excel, json")
# ):
#     """
#     导出专注度记录数据
    
#     - **权限要求**: 学生
#     - **功能说明**: 
#       - 导出当前学生的专注度记录数据
#       - 支持多种导出格式（CSV、Excel、JSON）
#       - 支持按类型、日期范围筛选
#       - 导出文件包含：记录ID、类型、分数、时长、创建时间等
#     - **流程**:
#       1. 根据筛选条件查询记录
#       2. 将数据转换为指定格式
#       3. 生成导出文件
#       4. 返回文件下载响应
#     - **返回**: 
#       - 文件下载响应（Content-Type根据格式设置）
#       - 文件名格式：focus_records_YYYYMMDD_HHMMSS.{format}
#     """
#     # TODO: 实现导出逻辑
#     # 1. 根据筛选条件查询记录
#     # 2. 根据export_format生成文件（CSV/Excel/JSON）
#     # 3. 使用FileResponse返回文件
#     # 4. 设置适当的Content-Type和文件名
#     raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="功能待实现")


@router.get("/{record_id}", response_model=FocusRecordResponse, summary="获取专注度记录详情")
async def get_record_detail(
    record_id: int,
    current_user: Annotated[User, Depends(get_current_student)],
    db: AsyncSession = Depends(get_db)
):
    """
    获取指定专注度记录的详细信息
    
    - **权限要求**: 学生
    - **权限验证**: 只能查看自己的记录
    """
    # 查询记录
    result = await db.execute(
        select(FocusRecord).where(
            and_(
                FocusRecord.record_id == record_id,
                FocusRecord.uploader_id == current_user.user_id
            )
        )
    )
    record = result.scalar_one_or_none()
    
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"记录不存在或无权访问 (record_id: {record_id})"
        )
    
    return FocusRecordResponse.model_validate(record)


# @router.delete("/{record_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除专注度记录")
# async def delete_record(
#     record_id: int,
#     current_user: Annotated[User, Depends(get_current_student)],
#     db: AsyncSession = Depends(get_db)
# ):
#     """
#     删除指定的专注度记录
    
#     - **权限要求**: 学生
#     - **权限验证**: 只能删除自己的记录
#     - **功能说明**: 
#       - 删除指定的专注度记录
#       - 同时删除关联的文件（视频、图片等）
#       - 如果记录不存在或无权访问，返回404或403错误
#     - **流程**:
#       1. 验证记录是否存在
#       2. 验证记录是否属于当前用户
#       3. 删除关联的文件（如果存在）
#       4. 删除数据库记录
#     - **返回**: 204 No Content（成功删除）
#     """
#     # TODO: 实现删除逻辑
#     # 1. 查询记录，验证存在性和权限
#     # 2. 删除关联文件（视频、图片、折线图等）
#     # 3. 删除数据库记录
#     # 4. 返回204状态码
#     raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="功能待实现")


# @router.delete("/batch", response_model=BatchDeleteResponse, summary="批量删除专注度记录")
# async def batch_delete_records(
#     batch_request: BatchDeleteRequest,
#     current_user: Annotated[User, Depends(get_current_student)],
#     db: AsyncSession = Depends(get_db)
# ):
#     """
#     批量删除专注度记录
    
#     - **权限要求**: 学生
#     - **权限验证**: 只能删除自己的记录
#     - **功能说明**: 
#       - 批量删除多个专注度记录
#       - 同时删除关联的文件（视频、图片等）
#       - 返回删除成功和失败的统计信息
#     - **流程**:
#       1. 验证所有记录是否属于当前用户
#       2. 逐个删除记录和关联文件
#       3. 统计成功和失败的数量
#     - **返回**: 
#       - deleted_count: 成功删除的记录数
#       - failed_count: 删除失败的记录数
#       - failed_record_ids: 删除失败的记录ID列表
#       - message: 操作结果消息
#     """
#     # TODO: 实现批量删除逻辑
#     # 1. 验证所有record_ids是否属于当前用户
#     # 2. 逐个删除记录和关联文件
#     # 3. 统计成功和失败的数量
#     # 4. 返回统计结果
#     raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="功能待实现")


@router.get("/{record_id}/download", summary="下载记录关联文件")
async def download_record_file(
    record_id: int,
    current_user: Annotated[User, Depends(get_current_student)],
    db: AsyncSession = Depends(get_db),
    file_type: str = Query("video", description="文件类型: video(视频), chart(折线图), original(原始文件)")
):
    """
    下载记录关联的文件
    
    - **权限要求**: 学生
    - **权限验证**: 只能下载自己的记录文件
    - **功能说明**: 
      - 下载记录关联的文件（视频、折线图等）
      - 支持下载处理后的视频、折线图、原始上传文件
      - 文件类型：
        - video: 处理后的视频文件（带分析结果）
        - chart: 折线图图片（PNG格式）
        - original: 原始上传的文件
    - **流程**:
      1. 验证记录是否存在和权限
      2. 根据file_type确定要下载的文件路径
      3. 验证文件是否存在
      4. 返回文件下载响应
    - **返回**: 
      - 文件下载响应（FileResponse）
      - 适当的Content-Type和文件名
    - **注意**: 
      - 如果文件不存在，返回404错误
      - 如果记录类型不支持该文件类型，返回400错误
    """
    from fastapi.responses import FileResponse
    
    # 1. 查询记录，验证存在性和权限
    result = await db.execute(
        select(FocusRecord).where(
            and_(
                FocusRecord.record_id == record_id,
                FocusRecord.uploader_id == current_user.user_id
            )
        )
    )
    record = result.scalar_one_or_none()
    
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"记录不存在或无权访问 (record_id: {record_id})"
        )
    
    # 2. 根据file_type确定文件路径
    file_path = None
    filename = None
    media_type = None
    
    if file_type == "video":
        # 处理后的视频文件
        if not record.file_url:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="该记录没有关联的视频文件"
            )
        file_path = record.file_url
        filename = os.path.basename(file_path)
        media_type = "video/mp4"
    
    elif file_type == "chart":
        # 折线图
        if not record.analysis_data or "chart_image_path" not in record.analysis_data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="该记录没有关联的折线图"
            )
        file_path = record.analysis_data["chart_image_path"]
        if not file_path or not os.path.exists(file_path):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="折线图文件不存在"
            )
        filename = os.path.basename(file_path)
        media_type = "image/png"
    
    elif file_type == "original":
        # 原始文件（目前实时视频没有原始文件，只有处理后的）
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="实时视频记录没有原始文件，请使用video类型下载处理后的视频"
        )
    
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"不支持的文件类型: {file_type}。支持的类型: video, chart, original"
        )
    
    # 3. 验证文件是否存在
    if not os.path.exists(file_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"文件不存在: {file_path}"
        )
    
    # 4. 返回文件下载响应
    return FileResponse(
        path=file_path,
        filename=filename,
        media_type=media_type
    )


@router.get(
    "/llm-config",
    response_model=LLMAnalysisConfigResponse,
    summary="获取大模型分析配置"
)
async def get_llm_analysis_config(
    current_user: Annotated[User, Depends(get_current_student)]
):
    """
    获取大模型分析配置
    
    - **权限要求**: 学生
    - **功能说明**: 获取当前是否启用大模型分析
    - **返回**: 大模型分析配置（是否启用）
    """
    enabled = get_llm_analysis_enabled()
    return LLMAnalysisConfigResponse(
        enabled=enabled,
        message="获取配置成功"
    )


@router.put(
    "/llm-config",
    response_model=LLMAnalysisConfigResponse,
    summary="设置大模型分析配置"
)
async def update_llm_analysis_config(
    config: LLMAnalysisConfig,
    current_user: Annotated[User, Depends(get_current_student)]
):
    """
    设置大模型分析配置
    
    - **权限要求**: 学生
    - **功能说明**: 设置是否启用大模型分析（实时视频分析完成后会调用大模型API生成建议）
    - **参数**:
        - enabled: 是否启用大模型分析（默认False）
    - **返回**: 更新后的配置
    """
    success = set_llm_analysis_enabled(config.enabled)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="保存配置失败，请检查Redis连接"
        )
    
    return LLMAnalysisConfigResponse(
        enabled=config.enabled,
        message=f"配置已更新：大模型分析{'已启用' if config.enabled else '已禁用'}"
    )

