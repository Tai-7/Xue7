"""
API依赖项：认证和权限检查
"""
from typing import Optional, Generator, Annotated
from datetime import datetime

from fastapi import Depends, HTTPException, status, Security
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from core.database import get_db
from core.config import settings
from models.user import User

# HTTP Bearer认证方案
security = HTTPBearer()


async def get_current_user(
        credentials: Annotated[HTTPAuthorizationCredentials, Security(security)],
        db: AsyncSession = Depends(get_db)
) -> User:
    """
    从JWT令牌中获取当前用户
    依赖项：用于需要用户登录的接口
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="无效的认证凭据或令牌已过期",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        # 检查 token 格式
        token = credentials.credentials.strip()
        parts = token.split('.')
        if len(parts) != 3:
            # 提供更详细的错误信息，帮助调试
            token_preview = token[:50] + "..." if len(token) > 50 else token
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Token格式错误：JWT token应该由3个部分组成（header.payload.signature），当前只有{len(parts)}个部分。Token长度: {len(token)}，Token预览: {token_preview}。请确保在Apifox中正确设置Authorization头为 'Bearer <完整token>'，且token未被截断。",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        # 解码JWT令牌
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM]
        )

        username: str = payload.get("sub")
        user_id_str: str = payload.get("user_id")
        role: str = payload.get("role")

        if username is None or user_id_str is None or role is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Token中缺少必要信息: username={username}, user_id={user_id_str}, role={role}",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        # 将字符串 user_id 转换为整数（数据库存储的是整数）
        try:
            user_id = int(user_id_str)
        except (ValueError, TypeError):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Token中的user_id格式错误: {user_id_str}",
                headers={"WWW-Authenticate": "Bearer"},
            )

        # 检查令牌是否过期（jose库已自动检查exp，这里做额外验证）
        exp_timestamp = payload.get("exp")
        if exp_timestamp:
            exp_time = datetime.fromtimestamp(exp_timestamp)
            if exp_time < datetime.utcnow():
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail=f"Token已过期，过期时间: {exp_time}",
                    headers={"WWW-Authenticate": "Bearer"},
                )

    except JWTError as e:
        # 提供更详细的错误信息
        error_msg = str(e)
        if "expired" in error_msg.lower() or "过期" in error_msg:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Token已过期: {error_msg}",
                headers={"WWW-Authenticate": "Bearer"},
            )
        elif "signature" in error_msg.lower() or "签名" in error_msg:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Token签名无效，可能是SECRET_KEY不匹配: {error_msg}",
                headers={"WWW-Authenticate": "Bearer"},
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Token解码失败: {error_msg}",
                headers={"WWW-Authenticate": "Bearer"},
            )

    # 从数据库获取用户
    result = await db.execute(
        select(User).where(
            (User.user_id == user_id) &
            (User.username == username) &
            (User.role == role)
        )
    )
    user = result.scalar_one_or_none()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"用户不存在: username={username}, user_id={user_id}, role={role}",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


async def get_current_active_user(
        current_user: Annotated[User, Depends(get_current_user)]
) -> User:
    """
    获取当前活跃用户（非封禁状态）
    """
    if current_user.status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="账号已被封禁，请联系管理员"
        )
    return current_user


# 角色权限检查函数
def require_role(required_role: str):
    """
    角色权限检查装饰器
    使用示例: @router.get("/", dependencies=[Depends(require_role("admin"))])
    """

    async def role_checker(
            current_user: Annotated[User, Depends(get_current_active_user)]
    ):
        # 管理员拥有所有权限
        if current_user.role == "admin":
            return current_user

        if current_user.role != required_role:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"需要{required_role}权限，当前用户是{current_user.role}"
            )
        return current_user

    return role_checker


# 特定角色的快捷依赖项
get_current_admin = require_role("admin")
get_current_teacher = require_role("teacher")
get_current_student = require_role("student")


async def get_admin_or_teacher(
        current_user: Annotated[User, Depends(get_current_active_user)]
) -> User:
    """
    获取管理员或教师用户（用于一些两者都可访问的接口）
    """
    if current_user.role not in ["admin", "teacher"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="需要管理员或教师权限"
        )
    return current_user

# 可选：班级权限检查（后续在teacher模块中完善）
# async def check_teacher_class_access(teacher_id: str, class_id: str, db: AsyncSession):
#     """检查教师是否有权限管理指定班级"""
#     pass


async def get_current_user_websocket(
    websocket: "WebSocket",
    token: Optional[str] = None,
    db: AsyncSession = None
) -> User:
    """
    从WebSocket连接中获取当前用户（通过查询参数或Header传递JWT Token）
    
    Args:
        websocket: WebSocket连接对象
        token: JWT Token（从查询参数获取，格式：?token=xxx）
        db: 数据库会话（需要从外部传入）
    
    Returns:
        User: 当前用户对象
    
    Raises:
        HTTPException: 如果认证失败
    """
    from fastapi import WebSocket, HTTPException, status
    
    # 从查询参数获取token
    if not token:
        # 尝试从查询参数获取
        query_params = dict(websocket.query_params)
        token = query_params.get("token")
    
    # 如果还是没有，尝试从Header获取（WebSocket可能不支持标准Authorization头）
    if not token:
        # WebSocket连接时，可以通过子协议或自定义头传递token
        # 这里我们使用查询参数方式
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="缺少认证Token，请在WebSocket连接URL中添加token查询参数，例如：ws://host/ws/video?token=YOUR_JWT_TOKEN"
        )
    
    try:
        # 解码JWT令牌
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM]
        )
        
        username: str = payload.get("sub")
        user_id_str: str = payload.get("user_id")
        role: str = payload.get("role")
        
        if username is None or user_id_str is None or role is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token中缺少必要信息"
            )
        
        user_id = int(user_id_str)
        
    except JWTError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Token无效或已过期: {str(e)}"
        )
    except (ValueError, TypeError) as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Token格式错误: {str(e)}"
        )
    
    # 从数据库获取用户
    if db is None:
        # 如果没有传入db，需要创建一个新的会话
        from core.database import get_db
        async for db_session in get_db():
            db = db_session
            break
    
    result = await db.execute(
        select(User).where(
            (User.user_id == user_id) &
            (User.username == username) &
            (User.role == role) &
            (User.status == "active")  # 只允许活跃用户
        )
    )
    user = result.scalar_one_or_none()
    
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户不存在或账号已被封禁"
        )
    
    return user