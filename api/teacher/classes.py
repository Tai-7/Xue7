"""
教师班级管理相关接口
"""
from typing import Annotated, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from api.deps import get_current_teacher
from core.database import get_db
from models.user import User
from models.classes import Class, ClassMembership
from schemas.classes import ClassResponse, ClassCreate, ClassMemberResponse

router = APIRouter(prefix="/classes", tags=["教师-班级管理"])


@router.get("", response_model=ClassResponse, summary="获取我管理的班级")
async def get_my_class(
    current_user: Annotated[User, Depends(get_current_teacher)],
    db: AsyncSession = Depends(get_db)
):
    """
    获取当前教师管理的班级信息
    
    - **权限要求**: 教师
    - **功能说明**: 返回该教师所属的班级（一个教师只属于一个班级）
    """
    # 查询教师所属的班级
    membership_result = await db.execute(
        select(Class)
        .join(ClassMembership, Class.class_id == ClassMembership.class_id)
        .where(
            and_(
                ClassMembership.user_id == current_user.user_id,
                ClassMembership.role_in_class == "teacher"
            )
        )
    )
    class_obj = membership_result.scalar_one_or_none()
    
    if not class_obj:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="您还没有被分配到任何班级"
        )
    
    return class_obj


@router.put("", response_model=ClassResponse, summary="更新我管理的班级信息")
async def update_my_class(
    class_data: ClassCreate,
    current_user: Annotated[User, Depends(get_current_teacher)],
    db: AsyncSession = Depends(get_db)
):
    """
    更新当前教师管理的班级信息
    
    - **权限要求**: 教师
    - **功能说明**: 只能更新自己所属的班级信息
    """
    # 查询教师所属的班级
    membership_result = await db.execute(
        select(Class)
        .join(ClassMembership, Class.class_id == ClassMembership.class_id)
        .where(
            and_(
                ClassMembership.user_id == current_user.user_id,
                ClassMembership.role_in_class == "teacher"
            )
        )
    )
    class_obj = membership_result.scalar_one_or_none()
    
    if not class_obj:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="您还没有被分配到任何班级"
        )
    
    # 检查班级名是否已被其他班级使用
    if class_data.class_name != class_obj.class_name:
        existing_class_result = await db.execute(
            select(Class).where(Class.class_name == class_data.class_name)
        )
        existing_class = existing_class_result.scalar_one_or_none()
        if existing_class:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="班级名已被使用"
            )
    
    # 更新班级信息
    class_obj.class_name = class_data.class_name
    if class_data.description is not None:
        class_obj.description = class_data.description
    
    await db.commit()
    await db.refresh(class_obj)
    
    return class_obj


@router.get("/members", response_model=List[ClassMemberResponse], summary="获取班级成员列表")
async def get_class_members(
    current_user: Annotated[User, Depends(get_current_teacher)],
    db: AsyncSession = Depends(get_db),
    role_filter: Optional[str] = Query(None, description="角色筛选: student, teacher")
):
    """
    获取当前教师管理的班级的成员列表
    
    - **权限要求**: 教师
    - **功能说明**: 返回该教师所属班级的所有成员
    """
    # 查询教师所属的班级
    membership_result = await db.execute(
        select(Class)
        .join(ClassMembership, Class.class_id == ClassMembership.class_id)
        .where(
            and_(
                ClassMembership.user_id == current_user.user_id,
                ClassMembership.role_in_class == "teacher"
            )
        )
    )
    class_obj = membership_result.scalar_one_or_none()
    
    if not class_obj:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="您还没有被分配到任何班级"
        )
    
    class_id = class_obj.class_id
    
    # 查询班级成员
    query = select(ClassMembership).where(ClassMembership.class_id == class_id)
    
    # 角色筛选
    if role_filter:
        if role_filter not in ['student', 'teacher']:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="角色筛选值无效，必须是: student, teacher"
            )
        query = query.where(ClassMembership.role_in_class == role_filter)
    
    members_result = await db.execute(query)
    members = members_result.scalars().all()
    
    # 构建返回数据，包含用户信息
    member_responses = []
    for member in members:
        # 获取用户信息
        user_result = await db.execute(
            select(User).where(User.user_id == member.user_id)
        )
        user = user_result.scalar_one_or_none()
        
        # 构建响应对象
        # 处理 role_in_class：如果是枚举对象则取 value，如果是字符串则直接使用
        role_value = member.role_in_class.value if hasattr(member.role_in_class, 'value') else member.role_in_class
        
        # 处理 user.status：如果是枚举对象则取 value，如果是字符串则直接使用
        user_status = user.status.value if user and hasattr(user.status, 'value') else (user.status if user else None)
        
        member_response = ClassMemberResponse(
            membership_id=member.membership_id,
            user_id=member.user_id,
            role_in_class=role_value,
            joined_at=member.joined_at,
            user_info={
                "username": user.username if user else None,
                "real_name": user.real_name if user else None,
                "phone": user.phone if user else None,
                "status": user_status
            } if user else None
        )
        member_responses.append(member_response)
    
    return member_responses


@router.delete("/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT, summary="移除班级成员")
async def remove_class_member(
    user_id: int,
    current_user: Annotated[User, Depends(get_current_teacher)],
    db: AsyncSession = Depends(get_db)
):
    """
    从当前教师管理的班级中移除成员
    
    - **权限要求**: 教师
    - **功能说明**: 
      - 只能从自己管理的班级中移除成员
      - 移除成员会从 class_memberships 表中删除相关记录
      - 不能移除自己（教师不能移除自己）
    """
    # 查询教师所属的班级
    teacher_membership_result = await db.execute(
        select(Class)
        .join(ClassMembership, Class.class_id == ClassMembership.class_id)
        .where(
            and_(
                ClassMembership.user_id == current_user.user_id,
                ClassMembership.role_in_class == "teacher"
            )
        )
    )
    class_obj = teacher_membership_result.scalar_one_or_none()
    
    if not class_obj:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="您还没有被分配到任何班级"
        )
    
    class_id = class_obj.class_id
    
    # 不能移除自己
    if user_id == current_user.user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="不能移除自己"
        )
    
    # 查询要移除的成员关系
    membership_result = await db.execute(
        select(ClassMembership).where(
            and_(
                ClassMembership.class_id == class_id,
                ClassMembership.user_id == user_id
            )
        )
    )
    membership = membership_result.scalar_one_or_none()
    
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="该用户不是该班级的成员"
        )
    
    # 删除成员关系（从 class_memberships 表中删除）
    await db.delete(membership)
    await db.commit()
    
    return None

