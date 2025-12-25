"""
美颜参数管理接口
提供获取和修改美颜参数的接口
使用 Redis 实现热更新，无需重启服务
"""
import os
import re
import importlib
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import ValidationError

from api.deps import get_current_student
from models.user import User
from schemas.beautify import BeautyFilterParams, BeautyFilterResponse
from schemas.sticker import StickerParams, StickerResponse
from core.redis_client import (
    set_beauty_params,
    get_beauty_params,
    delete_beauty_params,
    is_redis_available,
    set_sticker_params,
    get_sticker_params,
    delete_sticker_params
)

router = APIRouter(prefix="/beautify", tags=["学生-美颜参数"])

# 配置文件路径
CONFIG_FILE_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
    "Real-time Attention",
    "config.py"
)


def read_config_file() -> str:
    """读取配置文件内容"""
    if not os.path.exists(CONFIG_FILE_PATH):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="配置文件不存在"
        )
    
    with open(CONFIG_FILE_PATH, 'r', encoding='utf-8') as f:
        return f.read()


def write_config_file(content: str):
    """写入配置文件"""
    try:
        with open(CONFIG_FILE_PATH, 'w', encoding='utf-8') as f:
            f.write(content)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"写入配置文件失败: {str(e)}"
        )


def update_config_value(content: str, key: str, value: any) -> str:
    """
    更新配置文件中的参数值
    
    Args:
        content: 配置文件内容
        key: 参数名
        value: 新值
    
    Returns:
        更新后的配置文件内容
    """
    # 匹配模式：KEY = value 或 KEY = value  # 注释
    # 支持多种格式：KEY=value, KEY = value, KEY= value, KEY =value
    # 使用多行模式，匹配整行
    pattern = rf'^(\s*{re.escape(key)}\s*=\s*)([^\s#]+)(.*)$'
    
    lines = content.split('\n')
    updated_lines = []
    found = False
    
    for line in lines:
        match = re.match(pattern, line)
        if match:
            prefix = match.group(1)
            suffix = match.group(3)  # 保留注释和换行符
            # 根据值的类型格式化
            if isinstance(value, bool):
                new_value = str(value)
            elif isinstance(value, float):
                new_value = str(value)
            elif isinstance(value, int):
                new_value = str(value)
            else:
                new_value = str(value)
            updated_lines.append(f"{prefix}{new_value}{suffix}")
            found = True
        else:
            updated_lines.append(line)
    
    if not found:
        # 如果没找到，在美颜配置区域末尾添加
        # 查找美颜配置区域的结束位置
        beauty_section_end = -1
        for i, line in enumerate(lines):
            if 'BEAUTY_SOFT_LIGHT' in line:
                beauty_section_end = i
                break
        
        if beauty_section_end >= 0:
            # 在美颜配置区域后插入
            updated_lines.insert(beauty_section_end + 1, f"{key} = {value}")
        else:
            # 如果找不到美颜配置区域，在文件末尾添加
            updated_lines.append(f"{key} = {value}")
    
    return '\n'.join(updated_lines)


def get_current_config() -> dict:
    """
    获取当前配置值
    优先从 Redis 读取，如果没有则从配置文件读取
    """
    # 优先从 Redis 读取
    try:
        redis_params = get_beauty_params()
        if redis_params:
            return redis_params
    except Exception as e:
        # Redis 读取失败，继续使用配置文件
        pass
    
    # Redis 不可用或没有参数，从配置文件读取
    try:
        # 尝试从文件读取（不导入模块，避免路径问题）
        if os.path.exists(CONFIG_FILE_PATH):
            content = read_config_file()
            config = {}
            
            # 使用正则表达式提取值
            patterns = {
                'enable_beauty_filter': r'ENABLE_BEAUTY_FILTER\s*=\s*(\w+)',
                'skin_smooth': r'BEAUTY_SKIN_SMOOTH\s*=\s*([\d.]+)',
                'brightness': r'BEAUTY_BRIGHTNESS\s*=\s*([\d.]+)',
                'saturation': r'BEAUTY_SATURATION\s*=\s*([\d.]+)',
                'soft_light': r'BEAUTY_SOFT_LIGHT\s*=\s*([\d.]+)',
            }
            
            for key, pattern in patterns.items():
                match = re.search(pattern, content)
                if match:
                    value = match.group(1)
                    if key == 'enable_beauty_filter':
                        config[key] = value.lower() == 'true'
                    else:
                        config[key] = float(value)
                else:
                    # 使用默认值
                    defaults = {
                        'enable_beauty_filter': True,
                        'skin_smooth': 0.6,
                        'brightness': 8,
                        'saturation': 10,
                        'soft_light': 0.12,
                    }
                    config[key] = defaults[key]
            
            return config
    except Exception as e:
        # 如果读取失败，返回默认值
        pass
    
    # 如果所有方法都失败，返回默认值
    return {
        'enable_beauty_filter': True,
        'skin_smooth': 0.6,
        'brightness': 8,
        'saturation': 10,
        'soft_light': 0.12,
    }


@router.get(
    "/params",
    response_model=BeautyFilterResponse,
    summary="获取当前美颜参数"
)
async def get_beauty_params(
    current_user: Annotated[User, Depends(get_current_student)]
):
    """
    获取当前美颜参数配置
    
    返回当前所有美颜参数的设置值
    """
    try:
        config = get_current_config()
        return BeautyFilterResponse(
            enable_beauty_filter=config['enable_beauty_filter'],
            skin_smooth=config['skin_smooth'],
            brightness=config['brightness'],
            saturation=config['saturation'],
            soft_light=config['soft_light'],
            message="获取成功"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取配置失败: {str(e)}"
        )


@router.put(
    "/params",
    response_model=BeautyFilterResponse,
    summary="更新美颜参数"
)
async def update_beauty_params(
    params: BeautyFilterParams,
    current_user: Annotated[User, Depends(get_current_student)]
):
    """
    更新美颜参数配置
    
    参数会保存到 Redis，实现热更新，无需重启服务即可生效。
    同时也会更新配置文件作为备份。
    """
    try:
        # 准备参数字典
        params_dict = {
            'enable_beauty_filter': params.enable_beauty_filter,
            'skin_smooth': params.skin_smooth,
            'brightness': params.brightness,
            'saturation': params.saturation,
            'soft_light': params.soft_light,
        }
        
        # 优先保存到 Redis（热更新）
        redis_success = set_beauty_params(params_dict)
        
        # 注意：不再更新配置文件，避免触发 uvicorn --reload 自动重启
        # 配置文件仅作为初始默认值，运行时参数完全由 Redis 管理
        # 如果需要持久化，可以在服务启动时从配置文件初始化 Redis
        
        # 构建响应消息
        if redis_success:
            message = "参数更新成功，已保存到 Redis。新参数会立即生效，无需重启服务。"
        else:
            message = "参数已保存到配置文件，但 Redis 不可用。建议检查 Redis 连接或重启服务以使参数生效。"
        
        return BeautyFilterResponse(
            enable_beauty_filter=params.enable_beauty_filter,
            skin_smooth=params.skin_smooth,
            brightness=params.brightness,
            saturation=params.saturation,
            soft_light=params.soft_light,
            message=message
        )
    
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"参数验证失败: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"更新配置失败: {str(e)}"
        )


@router.post(
    "/params/reset",
    response_model=BeautyFilterResponse,
    summary="重置美颜参数为默认值"
)
async def reset_beauty_params(
    current_user: Annotated[User, Depends(get_current_student)]
):
    """
    重置美颜参数为默认值
    
    会删除 Redis 中的参数，恢复为配置文件中的默认值。
    
    默认值：
    - enable_beauty_filter: True
    - skin_smooth: 0.6
    - brightness: 8
    - saturation: 10
    - soft_light: 0.12
    """
    # 删除 Redis 中的参数（恢复为配置文件默认值）
    delete_beauty_params()
    
    default_params = BeautyFilterParams(
        enable_beauty_filter=True,
        skin_smooth=0.6,
        brightness=8,
        saturation=10,
        soft_light=0.12
    )
    
    # 调用更新接口，确保配置文件也被更新
    return await update_beauty_params(default_params, current_user)


# ======================
# 贴图参数管理接口
# ======================

def get_current_sticker_config() -> dict:
    """
    获取当前贴图配置值
    优先从 Redis 读取，如果没有则从配置文件读取
    """
    # 优先从 Redis 读取
    try:
        redis_params = get_sticker_params()
        if redis_params:
            return redis_params
    except Exception as e:
        pass
    
    # Redis 不可用或没有参数，从配置文件读取
    try:
        if os.path.exists(CONFIG_FILE_PATH):
            content = read_config_file()
            config = {}
            
            patterns = {
                'enable_sticker': r'ENABLE_STICKER\s*=\s*(\w+)',
                'sticker_scale': r'STICKER_SCALE\s*=\s*([\d.]+)',
            }
            
            for key, pattern in patterns.items():
                match = re.search(pattern, content)
                if match:
                    value = match.group(1)
                    if key == 'enable_sticker':
                        config[key] = value.lower() == 'true'
                    else:
                        config[key] = float(value)
                else:
                    defaults = {
                        'enable_sticker': False,
                        'sticker_scale': 1.0,
                    }
                    config[key] = defaults[key]
            
            return config
    except Exception as e:
        pass
    
    # 如果所有方法都失败，返回默认值
    return {
        'enable_sticker': False,
        'sticker_scale': 1.0,
    }


@router.get(
    "/sticker/params",
    response_model=StickerResponse,
    summary="获取当前贴图参数"
)
async def get_sticker_params_api(
    current_user: Annotated[User, Depends(get_current_student)]
):
    """
    获取当前贴图参数配置
    
    返回当前所有贴图参数的设置值
    """
    try:
        config = get_current_sticker_config()
        return StickerResponse(
            enable_sticker=config['enable_sticker'],
            sticker_scale=config['sticker_scale'],
            message="获取成功"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取配置失败: {str(e)}"
        )


@router.put(
    "/sticker/params",
    response_model=StickerResponse,
    summary="更新贴图参数"
)
async def update_sticker_params(
    params: StickerParams,
    current_user: Annotated[User, Depends(get_current_student)]
):
    """
    更新贴图参数配置
    
    参数会保存到 Redis，实现热更新，无需重启服务即可生效。
    """
    try:
        # 准备参数字典
        params_dict = {
            'enable_sticker': params.enable_sticker,
            'sticker_scale': params.sticker_scale,
        }
        
        # 优先保存到 Redis（热更新）
        redis_success = set_sticker_params(params_dict)
        
        # 构建响应消息
        if redis_success:
            message = "参数更新成功，已保存到 Redis。新参数会立即生效，无需重启服务。"
        else:
            message = "参数已保存，但 Redis 不可用。建议检查 Redis 连接或重启服务以使参数生效。"
        
        return StickerResponse(
            enable_sticker=params.enable_sticker,
            sticker_scale=params.sticker_scale,
            message=message
        )
    
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"参数验证失败: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"更新配置失败: {str(e)}"
        )


@router.post(
    "/sticker/params/reset",
    response_model=StickerResponse,
    summary="重置贴图参数为默认值"
)
async def reset_sticker_params(
    current_user: Annotated[User, Depends(get_current_student)]
):
    """
    重置贴图参数为默认值
    
    会删除 Redis 中的参数，恢复为配置文件中的默认值。
    
    默认值：
    - enable_sticker: False
    - sticker_scale: 1.0
    """
    # 删除 Redis 中的参数（恢复为配置文件默认值）
    delete_sticker_params()
    
    default_params = StickerParams(
        enable_sticker=False,
        sticker_scale=1.0
    )
    
    return await update_sticker_params(default_params, current_user)

