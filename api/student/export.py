from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import desc, and_, select
from typing import List, Optional
import pandas as pd
from io import BytesIO
import datetime
import json
from urllib.parse import quote

# 导入项目现有模块
from core.database import get_db
from api.deps import get_current_student
from models.user import User
from models.focus_record import FocusRecord

# 创建路由器 - 指定路径前缀
router = APIRouter(prefix="/records", tags=["学生-数据导出"])

@router.get("/export", summary="导出专注度记录数据")
async def export_focus_records(
    record_type: Optional[str] = Query(None, description="记录类型: image/video/realtime_video"),
    start_date: Optional[str] = Query(None, description="开始日期 (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="结束日期 (YYYY-MM-DD)"),
    format: str = Query("excel", description="导出格式: excel/csv/json"),
    current_student: User = Depends(get_current_student),
    db: AsyncSession = Depends(get_db)
):
    """
    导出学生的专注度记录数据
    """
    try:
        # 参数验证
        if format not in ["excel", "csv", "json"]:
            raise HTTPException(status_code=400, detail="导出格式必须是: excel, csv 或 json")
        
        # 构建查询条件
        conditions = [FocusRecord.uploader_id == current_student.user_id]
        
        # 记录类型筛选
        if record_type and record_type in ['image', 'video', 'realtime_video']:
            conditions.append(FocusRecord.record_type == record_type)
        elif record_type:
            raise HTTPException(status_code=400, detail="记录类型必须是: image, video 或 realtime_video")
        
        # 日期范围筛选
        if start_date:
            try:
                start_datetime = datetime.datetime.strptime(start_date, "%Y-%m-%d")
                conditions.append(FocusRecord.created_at >= start_datetime)
            except ValueError:
                raise HTTPException(status_code=400, detail="开始日期格式错误，请使用 YYYY-MM-DD 格式")
        
        if end_date:
            try:
                end_datetime = datetime.datetime.strptime(end_date, "%Y-%m-%d") + datetime.timedelta(days=1)
                conditions.append(FocusRecord.created_at < end_datetime)
            except ValueError:
                raise HTTPException(status_code=400, detail="结束日期格式错误，请使用 YYYY-MM-DD 格式")
        
        # 执行查询
        query = select(FocusRecord).where(and_(*conditions)).order_by(desc(FocusRecord.created_at))
        result = await db.execute(query)
        records = result.scalars().all()
        
        if not records:
            raise HTTPException(status_code=404, detail="没有找到符合条件的记录")
        
        # 准备导出数据
        export_data = []
        for record in records:
            record_data = {
                "记录ID": record.record_id,
                "记录类型": get_record_type_display(record.record_type),
                "平均专注度": float(record.avg_focus_score) if record.avg_focus_score else 0,
                "最高专注度": float(record.max_focus_score) if record.max_focus_score else 0,
                "最低专注度": float(record.min_focus_score) if record.min_focus_score else 0,
                "持续时间(秒)": record.duration_seconds or 0,
                "创建时间": record.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                #"文件链接": record.file_url or ""
            }
            export_data.append(record_data)
        
        # 生成文件名
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        clean_username = "".join(c for c in current_student.username if c.isalnum() or c in (' ', '-', '_')).rstrip()
        
        if format == "csv":
            filename = f"专注度记录_{clean_username}_{timestamp}.csv"
            return await export_to_csv(export_data, filename)
        elif format == "json":
            filename = f"专注度记录_{clean_username}_{timestamp}.json"
            return await export_to_json(export_data, filename)
        else:  # excel
            filename = f"专注度记录_{clean_username}_{timestamp}.xlsx"
            return await export_to_excel(export_data, filename)
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"数据导出失败: {str(e)}")

def get_record_type_display(record_type: str) -> str:
    """获取记录类型的中文显示"""
    type_mapping = {
        "image": "图片分析",
        "video": "视频分析", 
        "realtime_video": "实时视频分析"
    }
    return type_mapping.get(record_type, record_type)

async def export_to_excel(data: List[dict], filename: str) -> StreamingResponse:
    """导出为Excel格式"""
    if not data:
        raise HTTPException(status_code=400, detail="没有数据可导出")
    
    try:
        df = pd.DataFrame(data)
        
        output = BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            df.to_excel(writer, sheet_name='专注度记录', index=False)
            
            # 自动调整列宽
            worksheet = writer.sheets['专注度记录']
            for idx, col in enumerate(df.columns):
                max_len = max(df[col].astype(str).str.len().max(), len(col)) + 2
                worksheet.column_dimensions[chr(65 + idx)].width = min(max_len, 50)
        
        output.seek(0)
        
        return StreamingResponse(
            output,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename={quote(filename)}"}
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Excel导出失败: {str(e)}")

async def export_to_csv(data: List[dict], filename: str) -> StreamingResponse:
    """导出为CSV格式"""
    if not data:
        raise HTTPException(status_code=400, detail="没有数据可导出")
    
    try:
        df = pd.DataFrame(data)
        
        output = BytesIO()
        df.to_csv(output, index=False, encoding='utf-8-sig')
        output.seek(0)
        
        return StreamingResponse(
            output,
            media_type="text/csv; charset=utf-8-sig",
            headers={"Content-Disposition": f"attachment; filename={quote(filename)}"}
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"CSV导出失败: {str(e)}")

async def export_to_json(data: List[dict], filename: str) -> StreamingResponse:
    """导出为JSON格式"""
    try:
        output = BytesIO()
        json_data = {
            "export_time": datetime.datetime.now().isoformat(),
            "total_records": len(data),
            "records": data
        }
        
        json_str = json.dumps(json_data, ensure_ascii=False, indent=2, default=str)
        output.write(json_str.encode('utf-8'))
        output.seek(0)
        
        return StreamingResponse(
            output,
            media_type="application/json; charset=utf-8",
            headers={"Content-Disposition": f"attachment; filename={quote(filename)}"}
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"JSON导出失败: {str(e)}")