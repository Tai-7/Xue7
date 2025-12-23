from sqlalchemy import Column, String, Enum, TIMESTAMP, ForeignKey, Integer
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from core.database import Base


class Class(Base):
    __tablename__ = "classes"

    class_id = Column(Integer, primary_key=True, autoincrement=True)
    class_name = Column(String(50), unique=True, nullable=False, index=True)
    description = Column(String(255))
    created_by = Column(Integer, ForeignKey("users.user_id"))
    created_at = Column(TIMESTAMP, default=func.now())

    creator = relationship("User", foreign_keys=[created_by])
    members = relationship("ClassMembership", back_populates="class_", cascade="all, delete-orphan")


class ClassMembership(Base):
    __tablename__ = "class_memberships"

    membership_id = Column(Integer, primary_key=True, autoincrement=True)
    class_id = Column(Integer, ForeignKey("classes.class_id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)
    role_in_class = Column(Enum('teacher', 'student', name='class_role'), nullable=False)
    joined_at = Column(TIMESTAMP, default=func.now())

    class_ = relationship("Class", back_populates="members")
    user = relationship("User")

    __table_args__ = (({'sqlite_autoincrement': True},))