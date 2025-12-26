"""
Redis 客户端工具
用于存储和读取美颜参数等配置信息，实现热更新
"""
import json
import os
from typing import Optional, Dict, Any
from redis import Redis
from redis.exceptions import ConnectionError, TimeoutError
from dotenv import load_dotenv

load_dotenv()

# Redis 配置（从环境变量读取，避免循环导入）
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", "123456")
REDIS_DB = int(os.getenv("REDIS_DB", 0))

# 全局 Redis 连接（单例模式）
_redis_client: Optional[Redis] = None


def get_redis_client() -> Optional[Redis]:
    """
    获取 Redis 客户端（单例模式）
    
    Returns:
        Redis 客户端实例，如果连接失败则返回 None
    """
    global _redis_client
    
    if _redis_client is None:
        try:
            _redis_client = Redis(
                host=REDIS_HOST,
                port=REDIS_PORT,
                password=REDIS_PASSWORD if REDIS_PASSWORD else None,
                db=REDIS_DB,
                decode_responses=True,  # 自动解码为字符串
                socket_connect_timeout=5,  # 连接超时5秒
                socket_timeout=5,  # 操作超时5秒
                retry_on_timeout=True,  # 超时重试
            )
            # 测试连接
            _redis_client.ping()
        except (ConnectionError, TimeoutError, Exception) as e:
            print(f"⚠️  Redis 连接失败: {str(e)}，将使用配置文件默认值")
            _redis_client = None
    
    return _redis_client


def set_beauty_params(params: Dict[str, Any]) -> bool:
    """
    保存美颜参数到 Redis
    
    Args:
        params: 美颜参数字典，包含：
            - enable_beauty_filter: bool
            - skin_smooth: float
            - brightness: float
            - saturation: float
            - soft_light: float
    
    Returns:
        是否保存成功
    """
    client = get_redis_client()
    if client is None:
        return False
    
    try:
        key = "beauty:params"
        # 将参数转换为 JSON 字符串存储
        value = json.dumps(params)
        client.set(key, value)
        return True
    except Exception as e:
        print(f"⚠️  保存美颜参数到 Redis 失败: {str(e)}")
        return False


def get_beauty_params() -> Optional[Dict[str, Any]]:
    """
    从 Redis 获取美颜参数
    
    Returns:
        美颜参数字典，如果 Redis 不可用或不存在则返回 None
    """
    client = get_redis_client()
    if client is None:
        return None
    
    try:
        key = "beauty:params"
        value = client.get(key)
        if value:
            return json.loads(value)
        return None
    except Exception as e:
        print(f"⚠️  从 Redis 读取美颜参数失败: {str(e)}")
        return None


def delete_beauty_params() -> bool:
    """
    删除 Redis 中的美颜参数（恢复为配置文件默认值）
    
    Returns:
        是否删除成功
    """
    client = get_redis_client()
    if client is None:
        return False
    
    try:
        key = "beauty:params"
        client.delete(key)
        return True
    except Exception as e:
        print(f"⚠️  删除 Redis 美颜参数失败: {str(e)}")
        return False


def is_redis_available() -> bool:
    """
    检查 Redis 是否可用
    
    Returns:
        Redis 是否可用
    """
    client = get_redis_client()
    if client is None:
        return False
    
    try:
        client.ping()
        return True
    except Exception:
        return False


def set_sticker_params(params: Dict[str, Any]) -> bool:
    """
    保存贴图参数到 Redis
    
    Args:
        params: 贴图参数字典，包含：
            - enable_sticker: bool
            - sticker_scale: float
    
    Returns:
        是否保存成功
    """
    client = get_redis_client()
    if client is None:
        return False
    
    try:
        key = "sticker:params"
        value = json.dumps(params)
        client.set(key, value)
        return True
    except Exception as e:
        print(f"⚠️  保存贴图参数到 Redis 失败: {str(e)}")
        return False


def get_sticker_params() -> Optional[Dict[str, Any]]:
    """
    从 Redis 获取贴图参数
    
    Returns:
        贴图参数字典，如果 Redis 不可用或不存在则返回 None
    """
    client = get_redis_client()
    if client is None:
        return None
    
    try:
        key = "sticker:params"
        value = client.get(key)
        if value:
            return json.loads(value)
        return None
    except Exception as e:
        print(f"⚠️  从 Redis 读取贴图参数失败: {str(e)}")
        return None


def delete_sticker_params() -> bool:
    """
    删除 Redis 中的贴图参数（恢复为配置文件默认值）
    
    Returns:
        是否删除成功
    """
    client = get_redis_client()
    if client is None:
        return False
    
    try:
        key = "sticker:params"
        client.delete(key)
        return True
    except Exception as e:
        print(f"⚠️  删除 Redis 贴图参数失败: {str(e)}")
        return False


def set_llm_analysis_enabled(enabled: bool) -> bool:
    """
    设置是否启用大模型分析
    
    Args:
        enabled: 是否启用大模型分析
    
    Returns:
        是否保存成功
    """
    client = get_redis_client()
    if client is None:
        return False

    #在Pvthon中，字符串"false"在if条件下是True(非空字符串为真)，所以如果你传入字符串"false"，那么enabled ="false"#这是字符串，非空，所以if enabled 是 True那么 value ="true" if enabled else "false"就会变成"true"
    #因此，如果前端传入的是字符串"false"，那么实际上保存到Redis的是"true"
    # try:
    #     key = "llm:analysis_enabled"
    #     value = "true" if enabled else "false"
    #     client.set(key, value)
    #     return True
    # except Exception as e:
    #     print(f"⚠️  保存大模型分析开关到 Redis 失败: {str(e)}")
    #     return False

    try:
        key = "llm:analysis_enabled"
        value = "true" if enabled else "false"
        client.set(key, value)
        return enabled
    except Exception as e:
        print(f"⚠️  保存大模型分析开关到 Redis 失败: {str(e)}")
        return None


def get_llm_analysis_enabled() -> bool:
    """
    获取是否启用大模型分析（默认False）
    
    Returns:
        是否启用大模型分析，如果 Redis 不可用则返回 False
    """
    client = get_redis_client()
    if client is None:
        return False
    
    try:
        key = "llm:analysis_enabled"
        value = client.get(key)
        if value:
            return value.lower() == "true"
        return False  # 默认不启用
    except Exception as e:
        print(f"⚠️  从 Redis 读取大模型分析开关失败: {str(e)}")
        return False

