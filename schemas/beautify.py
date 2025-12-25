"""
美颜参数相关的 Schema
"""
from pydantic import BaseModel, Field
from typing import Optional


class BeautyFilterParams(BaseModel):
    """美颜参数"""
    enable_beauty_filter: bool = Field(True, description="是否启用美颜功能")
    skin_smooth: float = Field(0.6, ge=0.4, le=0.8, description="磨皮强度：0.4-0.8（默认0.6）")
    brightness: float = Field(8, ge=0, le=15, description="亮度：0-15（默认8）")
    saturation: float = Field(10, ge=0, le=20, description="饱和度：0-20（默认10）")
    soft_light: float = Field(0.12, ge=0.05, le=0.25, description="柔光：0.05-0.25（默认0.12）")


class BeautyFilterResponse(BaseModel):
    """美颜参数响应"""
    enable_beauty_filter: bool
    skin_smooth: float
    brightness: float
    saturation: float
    soft_light: float
    message: Optional[str] = None

