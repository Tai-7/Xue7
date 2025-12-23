"""
管理员审批相关接口
"""
from typing import Annotated, List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_

from api.deps import get_current_admin
from core.database import get_db
from models.user import User
from models.approval import Approval
from models.classes import Class, ClassMembership
from schemas.approval import ApprovalResponse, ApprovalReview

router = APIRouter(prefix="/approvals", tags=["管理员-审批管理"])


@router.get("", response_model=List[ApprovalResponse], summary="获取所有待审批申请")
async def get_pending_approvals(
    current_user: Annotated[User, Depends(get_current_admin)],
    db: AsyncSession = Depends(get_db),
    status_filter: str = Query("pending", description="审批状态筛选: pending, approved, rejected"),
    role_filter: Optional[str] = Query(None, description="角色筛选: student, teacher"),
    page: Optional[int] = Query(None, ge=1, description="页码，默认为1"),
    page_size: Optional[int] = Query(None, ge=1, le=100, description="每页数量，默认为10")
):
    """
    获取所有待审批的注册申请列表
    
    - **权限要求**: 管理员
    - **功能说明**: 
      - 管理员可以查看所有待审批的教师注册申请
      - 支持按状态、角色筛选
      - 支持分页查询
    """
    # 构建查询条件
    conditions = []
    
    # 状态筛选
    if status_filter:
        conditions.append(Approval.status == status_filter)
    
    # 角色筛选
    if role_filter:
        conditions.append(Approval.apply_role == role_filter)
    
    # 执行查询
    query = select(Approval)
    if conditions:
        query = query.where(and_(*conditions))
    
    # 按创建时间倒序排列
    query = query.order_by(Approval.created_at.desc())
    
    # 分页（处理空值情况）
    page_num = page if page is not None else 1
    page_size_num = page_size if page_size is not None else 10
    offset = (page_num - 1) * page_size_num
    query = query.offset(offset).limit(page_size_num)
    
    result = await db.execute(query)
    approvals = result.scalars().all()
    
    return approvals


@router.get("/{approval_id}", response_model=ApprovalResponse, summary="获取审批详情")
async def get_approval_detail(
    approval_id: int,
    current_user: Annotated[User, Depends(get_current_admin)],
    db: AsyncSession = Depends(get_db)
):
    """
    获取指定审批申请的详细信息
    
    - **权限要求**: 管理员
    - **参数说明**: approval_id - 审批申请ID
    """
    # 查询审批申请
    result = await db.execute(
        select(Approval).where(Approval.approval_id == approval_id)
    )
    approval = result.scalar_one_or_none()
    
    if not approval:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="审批申请不存在"
        )
    
    return approval


@router.post("/{approval_id}/approve", response_model=ApprovalResponse, summary="批准教师注册申请")
async def approve_teacher_registration(
    approval_id: int,
    review_data: ApprovalReview,
    current_user: Annotated[User, Depends(get_current_admin)],
    db: AsyncSession = Depends(get_db)
):
    """
    批准教师注册申请
    
    - **权限要求**: 管理员
    - **功能说明**: 
      - 管理员批准教师注册申请后，会在 users 表中创建对应的教师账号
      - 如果教师选择了班级，会处理班级相关逻辑：
        * 如果班级不存在，创建新班级并添加描述为"XX老师负责的班级"
        * 在 class_memberships 表中添加教师与班级的关系
        * 如果班级已存在，只在 class_memberships 表中添加关系
      - 审批记录状态更新为 'approved'
      - 可以添加审批备注
    - **流程**:
      1. 验证审批申请是否存在且状态为 'pending'
      2. 验证申请角色为 'teacher'
      3. 检查用户名和手机号是否已被使用
      4. 在 users 表中创建教师账号
      5. 处理班级相关逻辑（如果教师选择了班级）
      6. 更新审批记录状态和审批信息
    """
    # 1. 查询审批申请
    result = await db.execute(
        select(Approval).where(Approval.approval_id == approval_id)
    )
    approval = result.scalar_one_or_none()
    
    if not approval:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="审批申请不存在"
        )
    
    # 2. 验证状态为 'pending'
    if approval.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"该申请已处理，当前状态为: {approval.status}"
        )
    
    # 3. 验证申请角色为 'teacher'（管理员只能审批教师申请）
    if approval.apply_role != "teacher":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="管理员只能审批教师注册申请，学生申请需要由对应班级的教师审批"
        )
    
    # 4. 检查用户名和手机号是否已被使用
    user_check = await db.execute(
        select(User).where(
            or_(
                User.username == approval.applicant_username,
                User.phone == approval.applicant_phone
            )
        )
    )
    existing_user = user_check.scalar_one_or_none()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="用户名或手机号已被注册"
        )
    
    # 5. 创建教师账号
    new_user = User(
        username=approval.applicant_username,
        phone=approval.applicant_phone,
        password_hash=approval.password_hash,  # 使用审批表中的密码哈希
        real_name=approval.real_name,
        role="teacher",
        status="active"
    )
    
    db.add(new_user)
    await db.flush()  # 获取 user_id
    
    # 6. 处理班级相关逻辑
    if approval.target_class:
        # 检查班级是否存在
        class_result = await db.execute(
            select(Class).where(Class.class_name == approval.target_class)
        )
        existing_class = class_result.scalar_one_or_none()
        
        if not existing_class:
            # 班级不存在，创建新班级
            new_class = Class(
                class_name=approval.target_class,
                description=f"{approval.real_name}老师负责的班级",
                created_by=new_user.user_id
            )
            db.add(new_class)
            await db.flush()  # 获取 class_id
            
            # 将教师添加到班级成员表
            membership = ClassMembership(
                class_id=new_class.class_id,
                user_id=new_user.user_id,
                role_in_class="teacher"
            )
            db.add(membership)
        else:
            # 班级已存在，只添加成员关系
            # 检查是否已经存在成员关系
            membership_check = await db.execute(
                select(ClassMembership).where(
                    ClassMembership.class_id == existing_class.class_id,
                    ClassMembership.user_id == new_user.user_id
                )
            )
            existing_membership = membership_check.scalar_one_or_none()
            
            if not existing_membership:
                membership = ClassMembership(
                    class_id=existing_class.class_id,
                    user_id=new_user.user_id,
                    role_in_class="teacher"
                )
                db.add(membership)
    
    # 7. 验证请求中的状态为 'approved'
    if review_data.status != "approved":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="批准接口的状态必须为 'approved'"
        )
    
    # 8. 更新审批记录
    approval.status = "approved"
    approval.reviewed_at = datetime.utcnow()
    approval.reviewed_by = current_user.user_id
    if review_data.notes:
        approval.notes = review_data.notes
    
    await db.commit()
    await db.refresh(approval)
    
    return approval


@router.post("/{approval_id}/reject", response_model=ApprovalResponse, summary="拒绝教师注册申请")
async def reject_teacher_registration(
    approval_id: int,
    review_data: ApprovalReview,
    current_user: Annotated[User, Depends(get_current_admin)],
    db: AsyncSession = Depends(get_db)
):
    """
    拒绝教师注册申请
    
    - **权限要求**: 管理员
    - **功能说明**: 
      - 管理员拒绝教师注册申请
      - 审批记录状态更新为 'rejected'
      - 必须填写拒绝原因（notes字段）
    """
    # 1. 查询审批申请
    result = await db.execute(
        select(Approval).where(Approval.approval_id == approval_id)
    )
    approval = result.scalar_one_or_none()
    
    if not approval:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="审批申请不存在"
        )
    
    # 2. 验证状态为 'pending'
    if approval.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"该申请已处理，当前状态为: {approval.status}"
        )
    
    # 3. 验证申请角色为 'teacher'
    if approval.apply_role != "teacher":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="管理员只能拒绝教师注册申请"
        )
    
    # 4. 验证请求中的状态为 'rejected'
    if review_data.status != "rejected":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="拒绝接口的状态必须为 'rejected'"
        )
    
    # 5. 验证拒绝原因（notes字段）
    if not review_data.notes or not review_data.notes.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="拒绝申请时必须填写拒绝原因"
        )
    
    # 6. 更新审批记录
    approval.status = "rejected"
    approval.reviewed_at = datetime.utcnow()
    approval.reviewed_by = current_user.user_id
    approval.notes = review_data.notes
    
    await db.commit()
    await db.refresh(approval)
    
    return approval

