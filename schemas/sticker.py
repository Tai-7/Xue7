"""
贴图参数相关的 Schema
"""
from pydantic import BaseModel, Field
from typing import Optional


class StickerParams(BaseModel):
    """贴图参数"""
    enable_sticker: bool = Field(False, description="是否启用贴图功能")
    sticker_scale: float = Field(1.0, ge=0.5, le=2.0, description="贴图缩放比例：0.5-2.0（默认1.0）")


class StickerResponse(BaseModel):
    """贴图参数响应"""
    enable_sticker: bool
    sticker_scale: float
    message: Optional[str] = None



