"""
大模型分析配置相关Schema
"""
from pydantic import BaseModel, Field
from typing import Optional


class LLMAnalysisConfig(BaseModel):
    """大模型分析配置"""
    enabled: bool = Field(False, description="是否启用大模型分析（默认False）")


class LLMAnalysisConfigResponse(BaseModel):
    """大模型分析配置响应"""
    enabled: bool
    message: Optional[str] = None

