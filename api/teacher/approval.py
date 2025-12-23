"""
教师审批相关接口
"""
from typing import Annotated, List
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_current_teacher
from core.database import get_db
from models.user import User
from models.approval import Approval
from schemas.approval import ApprovalResponse, ApprovalReview

router = APIRouter(prefix="/approvals", tags=["教师-审批管理"])


@router.get("", response_model=List[ApprovalResponse], summary="获取待审批的学生注册申请")
async def get_pending_student_approvals(
    current_user: Annotated[User, Depends(get_current_teacher)],
    db: AsyncSession = Depends(get_db),
    class_id: str = Query(None, description="班级ID筛选"),
    status_filter: str = Query("pending", description="审批状态筛选: pending, approved, rejected"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(10, ge=1, le=100, description="每页数量")
):
    """
    获取待审批的学生注册申请列表
    
    - **权限要求**: 教师
    - **功能说明**: 
      - 教师只能查看自己管理的班级的学生注册申请
      - 只能审批申请角色为 'student' 的申请
      - 支持按班级、状态筛选
      - 支持分页查询
    """
    # TODO: 实现查询逻辑
    # 需要验证教师是否有权限管理指定班级
    return []


@router.get("/{approval_id}", response_model=ApprovalResponse, summary="获取审批详情")
async def get_approval_detail(
    approval_id: str,
    current_user: Annotated[User, Depends(get_current_teacher)],
    db: AsyncSession = Depends(get_db)
):
    """
    获取指定审批申请的详细信息
    
    - **权限要求**: 教师
    - **权限验证**: 只能查看自己管理的班级的学生申请
    - **参数说明**: approval_id - 审批申请ID
    """
    # TODO: 实现查询逻辑
    # 需要验证教师是否有权限查看该申请
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="功能待实现")


@router.post("/{approval_id}/approve", response_model=ApprovalResponse, summary="批准学生注册申请")
async def approve_student_registration(
    approval_id: str,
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
    # TODO: 实现审批逻辑
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="功能待实现")


@router.post("/{approval_id}/reject", response_model=ApprovalResponse, summary="拒绝学生注册申请")
async def reject_student_registration(
    approval_id: str,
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
    # TODO: 实现拒绝逻辑
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="功能待实现")

