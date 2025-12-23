"""
教师班级管理相关接口
"""
from typing import Annotated, List
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_current_teacher
from core.database import get_db
from models.user import User
from models.classes import Class, ClassMembership
from schemas.classes import ClassResponse, ClassCreate, ClassMemberResponse

router = APIRouter(prefix="/classes", tags=["教师-班级管理"])


@router.get("", response_model=List[ClassResponse], summary="获取我管理的班级列表")
async def get_my_classes(
    current_user: Annotated[User, Depends(get_current_teacher)],
    db: AsyncSession = Depends(get_db)
):
    """
    获取当前教师管理的所有班级列表
    
    - **权限要求**: 教师
    - **功能说明**: 返回该教师创建或管理的所有班级
    """
    # TODO: 实现查询逻辑
    return []


@router.post("", response_model=ClassResponse, status_code=status.HTTP_201_CREATED, summary="创建新班级")
async def create_class(
    class_data: ClassCreate,
    current_user: Annotated[User, Depends(get_current_teacher)],
    db: AsyncSession = Depends(get_db)
):
    """
    创建新班级
    
    - **权限要求**: 教师
    - **功能说明**: 
      - 教师可以创建新班级
      - 创建后自动成为该班级的教师
    """
    # TODO: 实现创建逻辑
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="功能待实现")


@router.get("/{class_id}", response_model=ClassResponse, summary="获取班级详情")
async def get_class_detail(
    class_id: str,
    current_user: Annotated[User, Depends(get_current_teacher)],
    db: AsyncSession = Depends(get_db)
):
    """
    获取指定班级的详细信息
    
    - **权限要求**: 教师
    - **权限验证**: 只能查看自己管理的班级
    - **参数说明**: class_id - 班级ID
    """
    # TODO: 实现查询逻辑
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="功能待实现")


@router.put("/{class_id}", response_model=ClassResponse, summary="更新班级信息")
async def update_class(
    class_id: str,
    class_data: ClassCreate,
    current_user: Annotated[User, Depends(get_current_teacher)],
    db: AsyncSession = Depends(get_db)
):
    """
    更新班级信息
    
    - **权限要求**: 教师
    - **权限验证**: 只能更新自己创建的班级
    """
    # TODO: 实现更新逻辑
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="功能待实现")


@router.delete("/{class_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除班级")
async def delete_class(
    class_id: str,
    current_user: Annotated[User, Depends(get_current_teacher)],
    db: AsyncSession = Depends(get_db)
):
    """
    删除班级
    
    - **权限要求**: 教师
    - **权限验证**: 只能删除自己创建的班级
    - **功能说明**: 删除班级会同时删除班级成员关系
    """
    # TODO: 实现删除逻辑
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="功能待实现")


@router.get("/{class_id}/members", response_model=List[ClassMemberResponse], summary="获取班级成员列表")
async def get_class_members(
    class_id: str,
    current_user: Annotated[User, Depends(get_current_teacher)],
    db: AsyncSession = Depends(get_db),
    role_filter: str = Query(None, description="角色筛选: student, teacher")
):
    """
    获取指定班级的成员列表
    
    - **权限要求**: 教师
    - **权限验证**: 只能查看自己管理的班级的成员
    """
    # TODO: 实现查询逻辑
    return []


@router.delete("/{class_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT, summary="移除班级成员")
async def remove_class_member(
    class_id: str,
    user_id: str,
    current_user: Annotated[User, Depends(get_current_teacher)],
    db: AsyncSession = Depends(get_db)
):
    """
    从班级中移除成员
    
    - **权限要求**: 教师
    - **权限验证**: 只能从自己管理的班级中移除成员
    """
    # TODO: 实现移除逻辑
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="功能待实现")

