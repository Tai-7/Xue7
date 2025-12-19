from datetime import datetime, timedelta
from typing import Optional, Union, Dict
from jose import JWTError, jwt

# 从配置导入
from core.config import settings


def verify_password(plain_password: str, stored_password: str) -> bool:
    """
    验证密码（明文比较，仅用于小组作业）
    注意：生产环境应使用密码哈希算法
    """
    return plain_password == stored_password


def get_password_hash(password: str) -> str:
    """
    获取密码（明文存储，仅用于小组作业）
    注意：生产环境应使用密码哈希算法（如 bcrypt）
    """
    return password


def create_access_token(
        data: Dict[str, Union[str, int]],
        expires_delta: Optional[timedelta] = None
) -> str:
    """
    创建JWT访问令牌
    """
    to_encode = data.copy()

    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(
        to_encode,
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM
    )

    return encoded_jwt


def verify_token(token: str) -> Dict[str, Union[str, int]]:
    """
    验证JWT令牌
    """
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM]
        )
        return payload
    except JWTError:
        return None