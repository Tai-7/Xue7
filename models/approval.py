from sqlalchemy import Column, String, Enum, TIMESTAMP, Text, ForeignKey, Integer
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from core.database import Base

class Approval(Base):
    __tablename__ = "approvals"

    approval_id = Column(Integer, primary_key=True, autoincrement=True)
    applicant_username = Column(String(50), nullable=False)
    applicant_phone = Column(String(20), nullable=False)
    password_hash = Column(String(255), nullable=False)
    real_name = Column(String(50), nullable=False)
    apply_role = Column(Enum('student', 'teacher', name='apply_role'), nullable=False)
    target_class = Column(String(50))
    status = Column(Enum('pending', 'approved', 'rejected', name='approval_status'), nullable=False, default='pending')
    reviewed_at = Column(TIMESTAMP)
    reviewed_by = Column(Integer, ForeignKey("users.user_id"))
    created_at = Column(TIMESTAMP, default=func.now())
    notes = Column(Text)

    reviewer = relationship("User", foreign_keys=[reviewed_by])