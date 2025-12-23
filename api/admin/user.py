"""
管理员用户管理相关接口
"""
from typing import Annotated, List
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_current_admin
from core.database import get_db
from models.user import User
from schemas.user import UserResponse

router = APIRouter(prefix="/users", tags=["管理员-用户管理"])


@router.get("", response_model=List[UserResponse], summary="获取所有用户列表")
async def get_all_users(
    current_user: Annotated[User, Depends(get_current_admin)],
    db: AsyncSession = Depends(get_db),
    role_filter: str = Query(None, description="角色筛选: student, teacher, admin"),
    status_filter: str = Query(None, description="状态筛选: active, suspended"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(10, ge=1, le=100, description="每页数量")
):
    """
    获取系统中所有用户列表
    
    - **权限要求**: 管理员
    - **功能说明**: 
      - 管理员可以查看所有用户信息
      - 支持按角色、状态筛选
      - 支持分页查询
    """
    # TODO: 实现查询逻辑
    return []


@router.get("/{user_id}", response_model=UserResponse, summary="获取用户详情")
async def get_user_detail(
    user_id: str,
    current_user: Annotated[User, Depends(get_current_admin)],
    db: AsyncSession = Depends(get_db)
):
    """
    获取指定用户的详细信息
    
    - **权限要求**: 管理员
    - **参数说明**: user_id - 用户ID
    """
    # TODO: 实现查询逻辑
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="功能待实现")


@router.put("/{user_id}/status", response_model=UserResponse, summary="更新用户状态")
async def update_user_status(
    user_id: str,
    new_status: str,
    current_user: Annotated[User, Depends(get_current_admin)],
    db: AsyncSession = Depends(get_db)
):
    """
    更新用户状态（激活/封禁）
    
    - **权限要求**: 管理员
    - **功能说明**: 
      - 管理员可以激活或封禁用户账号
      - 状态值: 'active' 或 'suspended'
    """
    # TODO: 实现状态更新逻辑
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="功能待实现")


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除用户")
async def delete_user(
    user_id: str,
    current_user: Annotated[User, Depends(get_current_admin)],
    db: AsyncSession = Depends(get_db)
):
    """
    删除用户账号
    
    - **权限要求**: 管理员
    - **功能说明**: 
      - 管理员可以删除用户账号
      - 删除前需要检查关联数据（如班级、记录等）
    """
    # TODO: 实现删除逻辑
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="功能待实现")

