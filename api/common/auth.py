"""
通用认证接口：登录、注册、令牌刷新
"""
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_

from api.deps import get_current_user
from core.database import get_db
from core.security import (
    verify_password,
    get_password_hash,
    create_access_token
)
from core.config import settings
from models.user import User
from models.approval import Approval
from models.classes import Class
from schemas.user import UserLogin, Token, UserCreate, UserResponse
from schemas.approval import ApprovalCreate

router = APIRouter(prefix="/auth", tags=["认证"])


@router.post("/login", response_model=Token, summary="用户登录（OAuth2格式）")
async def login(
        form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
        db: AsyncSession = Depends(get_db)
):
    """
    用户登录（使用OAuth2兼容格式）

    注意：前端应以表单格式提交：
    - username: 用户名
    - password: 密码
    """
    # 查找用户（支持用户名或手机号登录）
    result = await db.execute(
        select(User).where(
            or_(
                User.username == form_data.username,
                User.phone == form_data.username
            )
        )
    )
    user = result.scalar_one_or_none()

    # 验证用户存在且密码正确
    if not user or not verify_password(form_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名/手机号或密码错误",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 检查账号状态
    if user.status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"账号状态异常: {user.status}，请联系管理员"
        )

    # 创建访问令牌
    # 注意：JWT payload 需要字符串，但数据库存储的是整数，所以需要转换
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={
            "sub": user.username,
            "user_id": str(user.user_id),  # 转换为字符串用于 JWT
            "role": user.role,
            "real_name": user.real_name or ""
        },
        expires_delta=access_token_expires
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60  # 返回秒数
    }


@router.post("/login/json", response_model=Token, summary="用户登录（JSON格式）")
async def login_json(
        user_data: UserLogin,
        db: AsyncSession = Depends(get_db)
):
    """
    用户登录（JSON格式，更符合REST风格）
    """
    result = await db.execute(
        select(User).where(
            or_(
                User.username == user_data.username,
                User.phone == user_data.username
            )
        )
    )
    user = result.scalar_one_or_none()

    if not user or not verify_password(user_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名/手机号或密码错误",
        )

    if user.status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"账号状态异常: {user.status}"
        )

    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={
            "sub": user.username,
            "user_id": str(user.user_id),  # 转换为字符串用于 JWT
            "role": user.role,
            "real_name": user.real_name or ""
        },
        expires_delta=access_token_expires
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    }


@router.post("/register", status_code=status.HTTP_201_CREATED, summary="用户注册")
async def register(
        user_data: UserCreate,
        db: AsyncSession = Depends(get_db)
):
    """
    用户注册（提交到审批表）

    流程：
    1. 检查用户名/手机号是否已存在（在users表）
    2. 检查是否已有待审批的相同申请（在approvals表）
    3. 创建审批记录（status='pending'），包含用户选择的班级信息
    4. 等待管理员/教师审批
    
    注意：
    - 教师和学生注册时都可以选择班级（target_class）
    - 教师注册：管理员审批通过后，如果班级不存在会创建班级，并将教师添加到班级
    - 学生注册：需要对应班级的教师审批，教师会检查学生申请的班级是否为自己管理的班级
    """
    # 1. 检查正式用户表中是否已存在
    user_check = await db.execute(
        select(User).where(
            (User.username == user_data.username) |
            (User.phone == user_data.phone)
        )
    )
    if user_check.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="用户名或手机号已被注册"
        )

    # 2. 检查审批表中是否已有待审批的申请
    from sqlalchemy import and_
    approval_check = await db.execute(
        select(Approval).where(
            and_(
                ((Approval.applicant_username == user_data.username) |
                 (Approval.applicant_phone == user_data.phone)),
            Approval.status == "pending"  # 只检查待审批的
            )
        )
    )
    if approval_check.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="该账号已有待审批的申请，请耐心等待"
        )

    # 3. 创建审批记录
    new_approval = Approval(
        applicant_username=user_data.username,
        applicant_phone=user_data.phone,
        password_hash=get_password_hash(user_data.password),
        real_name=user_data.real_name or user_data.username,  # 默认使用用户名
        apply_role=user_data.role,
        target_class=user_data.target_class,  # 保存用户选择的班级
        status="pending"
    )

    db.add(new_approval)
    await db.commit()
    await db.refresh(new_approval)

    # 根据角色返回不同的提示信息
    role_message = {
        "student": "学生",
        "teacher": "教师",
        "admin": "管理员"
    }.get(user_data.role, "用户")

    review_info = ""
    if user_data.role == "teacher":
        review_info = "教师账号需要管理员审批。"
    elif user_data.role == "student":
        review_info = "学生账号需要对应班级的教师审批。"

    return {
        "message": f"{role_message}注册申请已提交",
        "detail": review_info + "审批通过后即可登录。",
        "approval_id": new_approval.approval_id,
        "apply_role": new_approval.apply_role,
        "status": new_approval.status
    }


@router.post("/token/refresh", response_model=Token, summary="刷新访问令牌")
async def refresh_token(
        current_user: Annotated[User, Depends(get_current_user)],
        db: AsyncSession = Depends(get_db)
):
    """
    刷新访问令牌（使用当前有效令牌获取新令牌）
    """
    # 验证用户状态
    if current_user.status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="账号状态异常，无法刷新令牌"
        )

    # 创建新令牌
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={
            "sub": current_user.username,
            "user_id": current_user.user_id,
            "role": current_user.role,
            "real_name": current_user.real_name or ""
        },
        expires_delta=access_token_expires
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    }


@router.get("/me", response_model=UserResponse, summary="获取当前用户信息")
async def get_current_user_info(
        current_user: Annotated[User, Depends(get_current_user)]
):
    """
    获取当前登录用户的详细信息
    """
    return current_user


@router.get("/classes", summary="获取班级列表（用于注册时选择）")
async def get_classes_list(
        db: AsyncSession = Depends(get_db)
):
    """
    获取所有班级列表，供用户注册时选择
    
    - **权限要求**: 无需认证（注册时使用）
    - **功能说明**: 
      - 返回数据库中所有班级的class_name列表
      - 用于注册界面下拉选择框
      - 按班级名称排序
    - **返回内容**: 
      - classes: 班级名称列表
      - 每个班级包含: class_id, class_name, description
    """
    result = await db.execute(
        select(Class.class_id, Class.class_name, Class.description)
        .order_by(Class.class_name.asc())
    )
    classes = result.all()
    
    return {
        "classes": [
            {
                "class_id": row[0],
                "class_name": row[1],
                "description": row[2]
            }
            for row in classes
        ]
    }