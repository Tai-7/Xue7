"""
教师审批相关接口
"""
from typing import Annotated, List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_

from api.deps import get_current_teacher
from core.database import get_db
from models.user import User
from models.approval import Approval
from models.classes import Class, ClassMembership
from schemas.approval import ApprovalResponse, ApprovalReview

router = APIRouter(prefix="/approvals", tags=["教师-审批管理"])


@router.get("", response_model=List[ApprovalResponse], summary="获取待审批的学生注册申请")
async def get_pending_student_approvals(
    current_user: Annotated[User, Depends(get_current_teacher)],
    db: AsyncSession = Depends(get_db),
    class_id: Optional[int] = Query(None, description="班级ID筛选"),
    status_filter: str = Query("pending", description="审批状态筛选: pending, approved, rejected"),
    page: Optional[int] = Query(None, ge=1, description="页码，默认为1"),
    page_size: Optional[int] = Query(None, ge=1, le=100, description="每页数量，默认为10")
):
    """
    获取待审批的学生注册申请列表
    
    - **权限要求**: 教师
    - **功能说明**: 
      - 教师只能查看自己管理的班级的学生注册申请
      - 只能查看申请角色为 'student' 的申请
      - 通过模糊匹配学生申请的班级名（target_class）与教师负责的班级名（class_name）
      - 支持按班级、状态筛选
      - 支持分页查询
    """
    # 1. 查询教师负责的所有班级
    teacher_classes_result = await db.execute(
        select(Class.class_name, Class.class_id)
        .join(ClassMembership, Class.class_id == ClassMembership.class_id)
        .where(
            and_(
                ClassMembership.user_id == current_user.user_id,
                ClassMembership.role_in_class == "teacher"
            )
        )
    )
    teacher_classes = teacher_classes_result.all()
    
    if not teacher_classes:
        # 教师没有负责任何班级，返回空列表
        return []
    
    # 获取教师负责的班级名列表和班级ID列表
    teacher_class_names = [tc.class_name for tc in teacher_classes]
    teacher_class_ids = [tc.class_id for tc in teacher_classes]
    
    # 如果指定了 class_id 筛选，验证该班级是否属于该教师
    if class_id is not None:
        if class_id not in teacher_class_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="您没有权限查看该班级的学生申请"
            )
        # 只查询指定班级的申请
        target_class_name = next((tc.class_name for tc in teacher_classes if tc.class_id == class_id), None)
        if target_class_name:
            teacher_class_names = [target_class_name]
    
    # 2. 构建查询条件：学生申请且班级名匹配
    conditions = [
        Approval.apply_role == "student"  # 只查询学生申请
    ]
    
    # 状态筛选
    if status_filter:
        conditions.append(Approval.status == status_filter)
    
    # 班级名模糊匹配：学生申请的 target_class 需要匹配教师负责的任一班级名
    # 使用 LIKE 进行模糊匹配
    class_match_conditions = []
    for class_name in teacher_class_names:
        class_match_conditions.append(Approval.target_class.like(f"%{class_name}%"))
    
    if class_match_conditions:
        conditions.append(or_(*class_match_conditions))
    else:
        # 如果没有匹配条件，返回空列表
        return []
    
    # 3. 执行查询
    query = select(Approval).where(and_(*conditions))
    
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
    current_user: Annotated[User, Depends(get_current_teacher)],
    db: AsyncSession = Depends(get_db)
):
    """
    获取指定审批申请的详细信息
    
    - **权限要求**: 教师
    - **权限验证**: 只能查看自己管理的班级的学生申请
    - **参数说明**: approval_id - 审批申请ID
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
    
    # 2. 验证申请角色为 'student'（教师只能审批学生申请）
    if approval.apply_role != "student":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="教师只能查看学生注册申请"
        )
    
    # 3. 验证教师是否有权限查看该申请（检查学生申请的班级是否是该教师负责的班级）
    if not approval.target_class:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="该申请未指定班级，您无权查看"
        )
    
    # 查询教师负责的所有班级
    teacher_classes_result = await db.execute(
        select(Class.class_name)
        .join(ClassMembership, Class.class_id == ClassMembership.class_id)
        .where(
            and_(
                ClassMembership.user_id == current_user.user_id,
                ClassMembership.role_in_class == "teacher"
            )
        )
    )
    teacher_class_names = [tc.class_name for tc in teacher_classes_result.all()]
    
    # 检查学生申请的班级名是否匹配教师负责的任一班级名（模糊匹配）
    has_permission = False
    for class_name in teacher_class_names:
        if class_name in approval.target_class or approval.target_class in class_name:
            has_permission = True
            break
    
    if not has_permission:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="您没有权限查看该班级的学生申请"
        )
    
    return approval


@router.post("/{approval_id}/approve", response_model=ApprovalResponse, summary="批准学生注册申请")
async def approve_student_registration(
    approval_id: int,
    review_data: ApprovalReview,
    current_user: Annotated[User, Depends(get_current_teacher)],
    db: AsyncSession = Depends(get_db)
):
    """
    批准学生注册申请
    
    - **权限要求**: 教师
    - **权限验证**: 只能审批自己管理的班级的学生申请
    - **功能说明**: 
      - 教师批准学生注册申请后，会在 users 表中创建对应的学生账号
      - 同时将学生添加到对应的班级（class_memberships表）
      - 审批记录状态更新为 'approved'
      - 可以添加审批备注
    - **流程**:
      1. 验证审批申请是否存在且状态为 'pending'
      2. 验证申请角色为 'student'
      3. 验证教师是否有权限管理该班级
      4. 在 users 表中创建学生账号
      5. 在 class_memberships 表中添加学生到班级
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
    
    # 3. 验证申请角色为 'student'（教师只能审批学生申请）
    if approval.apply_role != "student":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="教师只能审批学生注册申请"
        )
    
    # 4. 验证学生申请的班级是否是该教师负责的班级
    if not approval.target_class:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="该申请未指定班级，无法审批"
        )
    
    # 查询教师负责的所有班级（包括班级名和班级ID）
    teacher_classes_result = await db.execute(
        select(Class.class_id, Class.class_name)
        .join(ClassMembership, Class.class_id == ClassMembership.class_id)
        .where(
            and_(
                ClassMembership.user_id == current_user.user_id,
                ClassMembership.role_in_class == "teacher"
            )
        )
    )
    teacher_classes = teacher_classes_result.all()
    
    if not teacher_classes:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="您没有负责任何班级，无法审批学生申请"
        )
    
    # 查找匹配的班级（模糊匹配）
    matched_class = None
    for tc in teacher_classes:
        if tc.class_name in approval.target_class or approval.target_class in tc.class_name:
            matched_class = tc
            break
    
    if not matched_class:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="您没有权限审批该班级的学生申请"
        )
    
    # 5. 检查用户名和手机号是否已被使用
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
    
    # 6. 创建学生账号
    new_user = User(
        username=approval.applicant_username,
        phone=approval.applicant_phone,
        password_hash=approval.password_hash,  # 使用审批表中的密码哈希
        real_name=approval.real_name,
        role="student",
        status="active"
    )
    
    db.add(new_user)
    await db.flush()  # 获取 user_id
    
    # 7. 将学生添加到对应的班级（class_memberships表）
    # 检查是否已经存在成员关系
    membership_check = await db.execute(
        select(ClassMembership).where(
            ClassMembership.class_id == matched_class.class_id,
            ClassMembership.user_id == new_user.user_id
        )
    )
    existing_membership = membership_check.scalar_one_or_none()
    
    if not existing_membership:
        membership = ClassMembership(
            class_id=matched_class.class_id,
            user_id=new_user.user_id,
            role_in_class="student"
        )
        db.add(membership)
    
    # 8. 验证请求中的状态为 'approved'
    if review_data.status != "approved":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="批准接口的状态必须为 'approved'"
        )
    
    # 9. 更新审批记录
    approval.status = "approved"
    approval.reviewed_at = datetime.utcnow()
    approval.reviewed_by = current_user.user_id
    if review_data.notes:
        approval.notes = review_data.notes
    
    await db.commit()
    await db.refresh(approval)
    
    return approval


@router.post("/{approval_id}/reject", response_model=ApprovalResponse, summary="拒绝学生注册申请")
async def reject_student_registration(
    approval_id: int,
    review_data: ApprovalReview,
    current_user: Annotated[User, Depends(get_current_teacher)],
    db: AsyncSession = Depends(get_db)
):
    """
    拒绝学生注册申请
    
    - **权限要求**: 教师
    - **权限验证**: 只能拒绝自己管理的班级的学生申请
    - **功能说明**: 
      - 教师拒绝学生注册申请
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
    
    # 3. 验证申请角色为 'student'（教师只能拒绝学生申请）
    if approval.apply_role != "student":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="教师只能拒绝学生注册申请"
        )
    
    # 4. 验证学生申请的班级是否是该教师负责的班级
    if not approval.target_class:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="该申请未指定班级，无法审批"
        )
    
    # 查询教师负责的所有班级
    teacher_classes_result = await db.execute(
        select(Class.class_name)
        .join(ClassMembership, Class.class_id == ClassMembership.class_id)
        .where(
            and_(
                ClassMembership.user_id == current_user.user_id,
                ClassMembership.role_in_class == "teacher"
            )
        )
    )
    teacher_class_names = [tc.class_name for tc in teacher_classes_result.all()]
    
    if not teacher_class_names:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="您没有负责任何班级，无法审批学生申请"
        )
    
    # 检查学生申请的班级名是否匹配教师负责的任一班级名（模糊匹配）
    has_permission = False
    for class_name in teacher_class_names:
        if class_name in approval.target_class or approval.target_class in class_name:
            has_permission = True
            break
    
    if not has_permission:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="您没有权限拒绝该班级的学生申请"
        )
    
    # 5. 验证请求中的状态为 'rejected'
    if review_data.status != "rejected":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="拒绝接口的状态必须为 'rejected'"
        )
    
    # 6. 验证拒绝原因（notes字段）
    if not review_data.notes or not review_data.notes.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="拒绝申请时必须填写拒绝原因"
        )
    
    # 7. 更新审批记录
    approval.status = "rejected"
    approval.reviewed_at = datetime.utcnow()
    approval.reviewed_by = current_user.user_id
    approval.notes = review_data.notes
    
    await db.commit()
    await db.refresh(approval)
    
    return approval

