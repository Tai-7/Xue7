import uuid
from sqlalchemy import Column, String, Enum, TIMESTAMP
from sqlalchemy.sql import func
from core.database import Base

class User(Base):
    __tablename__ = "users"

    user_id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    username = Column(String(50), unique=True, nullable=False, index=True)
    phone = Column(String(20), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    real_name = Column(String(50))
    role = Column(Enum('student', 'teacher', 'admin', name='user_role'), nullable=False, default='student')
    status = Column(Enum('active', 'suspended', name='user_status'), nullable=False, default='active')
    created_at = Column(TIMESTAMP, default=func.now())
    updated_at = Column(TIMESTAMP, default=func.now(), onupdate=func.now())