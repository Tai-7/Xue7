#!/usr/bin/env python3
"""
创建数据库表的脚本
使用方法: python scripts/create_tables.py
"""
import asyncio
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.database import engine, Base
from models import user, approval, classes, focus_record


async def create_tables():
    """创建所有数据库表"""
    print("🔄 开始创建数据库表...")
    
    try:
        # 使用异步引擎创建表
        async with engine.begin() as conn:
            # 使用 run_sync 执行同步的 create_all 操作
            await conn.run_sync(Base.metadata.create_all)
        
        print("✅ 数据库表创建成功！")
        print("\n已创建的表：")
        print("  - users")
        print("  - approvals")
        print("  - classes")
        print("  - class_memberships")
        print("  - focus_records")
        
    except Exception as e:
        print(f"❌ 创建表时出错: {e}")
        raise
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(create_tables())















