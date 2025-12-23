from sqlalchemy import Column, String, Enum, TIMESTAMP, Text, ForeignKey, DECIMAL, Integer, JSON
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from core.database import Base

class FocusRecord(Base):
    __tablename__ = "focus_records"

    record_id = Column(String(36), primary_key=True, default=func.uuid())
    uploader_id = Column(String(36), ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)
    uploader_role = Column(Enum('student', 'teacher', name='uploader_role'), nullable=False)
    record_type = Column(Enum('image', 'video', 'realtime_video', name='record_type'), nullable=False)
    file_url = Column(Text)
    avg_focus_score = Column(DECIMAL(5, 2))
    max_focus_score = Column(DECIMAL(5, 2))
    min_focus_score = Column(DECIMAL(5, 2))
    duration_seconds = Column(Integer)
    analysis_data = Column(JSON)
    created_at = Column(TIMESTAMP, default=func.now())

    uploader = relationship("User")