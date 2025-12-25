"""
学生专注度记录删除接口
提供单个删除和批量删除功能
"""
from typing import List, Annotated
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, delete
import os
import aiofiles

from api.deps import get_current_student
from core.database import get_db
from core.config import settings
from models.user import User
from models.focus_record import FocusRecord
from schemas.focus_record import BatchDeleteRequest, BatchDeleteResponse

router = APIRouter(prefix="/records", tags=["学生-专注度记录"])


async def delete_associated_files(record: FocusRecord):
    """
    删除记录关联的所有文件
    
    Args:
        record: 专注度记录对象
    """
    files_to_delete = []
    
    # 1. 删除主视频文件
    if record.file_url and os.path.exists(record.file_url):
        files_to_delete.append(record.file_url)
    
    # 2. 删除折线图文件
    if record.analysis_data and "chart_image_path" in record.analysis_data:
        chart_path = record.analysis_data["chart_image_path"]
        if chart_path and os.path.exists(chart_path):
            files_to_delete.append(chart_path)
    
    # 3. 删除临时文件或原始文件（如果有）
    if record.analysis_data and "temp_files" in record.analysis_data:
        temp_files = record.analysis_data["temp_files"]
        if isinstance(temp_files, list):
            for temp_file in temp_files:
                if os.path.exists(temp_file):
                    files_to_delete.append(temp_file)
    
    # 异步删除所有文件
    for file_path in files_to_delete:
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
                print(f"已删除文件: {file_path}")
        except Exception as e:
            print(f"删除文件失败 {file_path}: {str(e)}")
            # 文件删除失败不阻止记录删除，只记录日志

@router.delete(
    "/batch",
    response_model=BatchDeleteResponse,
    summary="批量删除专注度记录"
)
async def batch_delete_records(
    batch_request: BatchDeleteRequest,
    current_user: Annotated[User, Depends(get_current_student)],
    db: AsyncSession = Depends(get_db)
):
    """
    批量删除专注度记录
    
    - **权限要求**: 学生
    - **权限验证**: 只能删除自己的记录
    - **功能说明**: 
      - 批量删除多个专注度记录
      - 同时删除关联的文件（视频、图片等）
      - 返回删除成功和失败的统计信息
    
    - **流程**:
      1. 验证所有记录是否属于当前用户
      2. 逐个删除记录和关联文件
      3. 统计成功和失败的数量
    
    - **返回**: 
      - deleted_count: 成功删除的记录数
      - failed_count: 删除失败的记录数
      - failed_record_ids: 删除失败的记录ID列表
      - message: 操作结果消息
    """
    try:
        record_ids = batch_request.record_ids
        
        if not record_ids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="记录ID列表不能为空"
            )
        
        if len(record_ids) > 100:  # 防止一次性删除过多记录
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="单次最多删除100条记录"
            )
        
        # 1. 查询所有记录，验证存在性和权限
        result = await db.execute(
            select(FocusRecord).where(
                and_(
                    FocusRecord.record_id.in_(record_ids),
                    FocusRecord.uploader_id == current_user.user_id
                )
            )
        )
        records = result.scalars().all()
        
        # 检查是否所有记录都存在且有权访问
        found_record_ids = {record.record_id for record in records}
        not_found_ids = set(record_ids) - found_record_ids
        
        if not_found_ids:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"以下记录不存在或无权访问: {sorted(not_found_ids)}"
            )
        
        deleted_count = 0
        failed_record_ids = []
        
        # 2. 逐个删除记录
        for record in records:
            try:
                # 删除关联文件
                await delete_associated_files(record)
                
                # 删除数据库记录
                await db.delete(record)
                deleted_count += 1
                
            except Exception as e:
                failed_record_ids.append(record.record_id)
                print(f"删除记录 {record.record_id} 失败: {str(e)}")
                # 继续处理其他记录
        
        # 提交事务
        await db.commit()
        
        # 3. 构建响应
        failed_count = len(failed_record_ids)
        
        if failed_count == 0:
            message = f"成功删除 {deleted_count} 条记录"
        else:
            message = f"成功删除 {deleted_count} 条记录，{failed_count} 条记录删除失败"
        
        return BatchDeleteResponse(
            deleted_count=deleted_count,
            failed_count=failed_count,
            failed_record_ids=failed_record_ids,
            message=message
        )
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"批量删除失败: {str(e)}"
        )



@router.delete(
    "/{record_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="删除专注度记录"
)
async def delete_record(
    record_id: int,
    current_user: Annotated[User, Depends(get_current_student)],
    db: AsyncSession = Depends(get_db)
):
    """
    删除指定的专注度记录
    
    - **权限要求**: 学生
    - **权限验证**: 只能删除自己的记录
    - **功能说明**: 
      - 删除指定的专注度记录
      - 同时删除关联的文件（视频、图片、折线图等）
      - 如果记录不存在或无权访问，返回404错误
    
    - **流程**:
      1. 验证记录是否存在且属于当前用户
      2. 删除关联的文件
      3. 删除数据库记录
    
    - **返回**: 204 No Content（成功删除）
    """
    try:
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
        
        # 2. 删除关联的文件
        await delete_associated_files(record)
        
        # 3. 删除数据库记录
        await db.delete(record)
        await db.commit()
        
        return None  # 返回204 No Content
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"删除记录失败: {str(e)}"
        )





