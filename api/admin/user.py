"""
管理员用户管理相关接口
"""
from typing import Annotated, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_

from api.deps import get_current_admin
from core.database import get_db
from models.user import User
from models.classes import Class, ClassMembership
from models.approval import Approval
from schemas.user import UserResponse, UserStatusUpdate

router = APIRouter(prefix="/users", tags=["管理员-用户管理"])


@router.get("", response_model=List[UserResponse], summary="获取所有用户列表")
async def get_all_users(
    current_user: Annotated[User, Depends(get_current_admin)],
    db: AsyncSession = Depends(get_db),
    role_filter: Optional[str] = Query(None, description="角色筛选: student, teacher, admin"),
    status_filter: Optional[str] = Query(None, description="状态筛选: active, suspended"),
    page: Optional[int] = Query(None, ge=1, description="页码，默认为1"),
    page_size: Optional[int] = Query(None, ge=1, le=100, description="每页数量，默认为10")
):
    """
    获取系统中所有用户列表
    
    - **权限要求**: 管理员
    - **功能说明**: 
      - 管理员可以查看所有用户信息
      - 支持按角色、状态筛选
      - 支持分页查询
    """
    # 构建查询
    query = select(User)
    
    # 应用筛选条件
    conditions = []
    if role_filter:
        if role_filter not in ['student', 'teacher', 'admin']:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="角色筛选值无效，必须是: student, teacher, admin"
            )
        conditions.append(User.role == role_filter)
    
    if status_filter:
        if status_filter not in ['active', 'suspended']:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="状态筛选值无效，必须是: active, suspended"
            )
        conditions.append(User.status == status_filter)
    
    if conditions:
        query = query.where(and_(*conditions))
    
    # 应用分页（处理空值情况）
    page_num = page if page is not None else 1
    page_size_num = page_size if page_size is not None else 10
    offset = (page_num - 1) * page_size_num
    query = query.offset(offset).limit(page_size_num)
    
    # 执行查询
    result = await db.execute(query)
    users = result.scalars().all()
    
    return users


@router.get("/{user_id}", response_model=UserResponse, summary="获取用户详情")
async def get_user_detail(
    user_id: int,
    current_user: Annotated[User, Depends(get_current_admin)],
    db: AsyncSession = Depends(get_db)
):
    """
    获取指定用户的详细信息
    
    - **权限要求**: 管理员
    - **参数说明**: user_id - 用户ID
    """
    # 查询用户
    result = await db.execute(
        select(User).where(User.user_id == user_id)
    )
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"用户不存在 (user_id: {user_id})"
        )
    
    return user


@router.put("/{user_id}/status", response_model=UserResponse, summary="更新用户状态")
async def update_user_status(
    user_id: int,
    status_data: UserStatusUpdate,
    current_user: Annotated[User, Depends(get_current_admin)],
    db: AsyncSession = Depends(get_db)
):
    """
    更新用户状态（激活/封禁）
    
    - **权限要求**: 管理员
    - **功能说明**: 
      - 管理员可以激活或封禁用户账号
      - 状态值: 'active' 或 'suspended'
      - 不能封禁自己
    """
    # 查询用户
    result = await db.execute(
        select(User).where(User.user_id == user_id)
    )
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"用户不存在 (user_id: {user_id})"
        )
    
    # 不能封禁自己
    if user_id == current_user.user_id and status_data.status.value == "suspended":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="不能封禁自己的账号"
        )
    
    # 更新状态
    user.status = status_data.status.value
    
    await db.commit()
    await db.refresh(user)
    
    return user


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除用户")
async def delete_user(
    user_id: int,
    current_user: Annotated[User, Depends(get_current_admin)],
    db: AsyncSession = Depends(get_db)
):
    """
    删除用户账号
    
    - **权限要求**: 管理员
    - **功能说明**: 
      - 管理员只能删除没有班级的用户（即 class_memberships 表中没有该用户的记录）
      - 不能删除自己
      - 删除时会自动处理关联数据：
        * focus_records: 级联删除（ondelete="CASCADE"）
        * class_memberships: 手动删除（如果存在）
        * classes.created_by: 设置为 NULL
        * approvals.reviewed_by: 设置为 NULL
      - 也可以删除审批表中没有班级申请的注册申请（target_class 为空的审批记录）
    """
    # 查询用户
    result = await db.execute(
        select(User).where(User.user_id == user_id)
    )
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"用户不存在 (user_id: {user_id})"
        )
    
    # 不能删除自己
    if user_id == current_user.user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="不能删除自己的账号"
        )
    
    # 检查用户是否有班级（class_memberships 表中是否有该用户的记录）
    membership_result = await db.execute(
        select(ClassMembership).where(ClassMembership.user_id == user_id)
    )
    memberships = membership_result.scalars().all()
    
    if memberships:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="不能删除有班级的用户，请先从班级中移除该用户"
        )
    
    # 处理关联数据
    # 1. 将 classes.created_by 设置为 NULL（如果该用户创建了班级）
    classes_result = await db.execute(
        select(Class).where(Class.created_by == user_id)
    )
    classes = classes_result.scalars().all()
    for class_obj in classes:
        class_obj.created_by = None
    
    # 2. 将 approvals.reviewed_by 设置为 NULL（如果该用户审批过申请）
    approvals_result = await db.execute(
        select(Approval).where(Approval.reviewed_by == user_id)
    )
    approvals = approvals_result.scalars().all()
    for approval in approvals:
        approval.reviewed_by = None
    
    # 3. 删除审批表中没有班级申请的注册申请（target_class 为空的审批记录）
    # 这里指的是删除该用户申请的、且 target_class 为空的审批记录
    empty_class_approvals_result = await db.execute(
        select(Approval).where(
            and_(
                Approval.applicant_username == user.username,
                Approval.target_class.is_(None)
            )
        )
    )
    empty_class_approvals = empty_class_approvals_result.scalars().all()
    for approval in empty_class_approvals:
        await db.delete(approval)
    
    # 4. 删除用户（focus_records 会自动级联删除）
    await db.delete(user)
    await db.commit()
    
    return None

