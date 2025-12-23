from sqlalchemy import Column, String, Enum, TIMESTAMP, ForeignKey
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from core.database import Base


class Class(Base):
    __tablename__ = "classes"

    class_id = Column(String(36), primary_key=True, default=func.uuid())
    class_name = Column(String(50), unique=True, nullable=False, index=True)
    description = Column(String(255))
    created_by = Column(String(36), ForeignKey("users.user_id"))
    created_at = Column(TIMESTAMP, default=func.now())

    creator = relationship("User", foreign_keys=[created_by])
    members = relationship("ClassMembership", back_populates="class_", cascade="all, delete-orphan")


class ClassMembership(Base):
    __tablename__ = "class_memberships"

    membership_id = Column(String(36), primary_key=True, default=func.uuid())
    class_id = Column(String(36), ForeignKey("classes.class_id", ondelete="CASCADE"), nullable=False)
    user_id = Column(String(36), ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)
    role_in_class = Column(Enum('teacher', 'student', name='class_role'), nullable=False)
    joined_at = Column(TIMESTAMP, default=func.now())

    class_ = relationship("Class", back_populates="members")
    user = relationship("User")

    __table_args__ = (({'sqlite_autoincrement': True},))