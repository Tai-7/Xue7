#!/usr/bin/env python3
"""
初始化测试数据脚本
创建管理员账号和3个教师账号，并为每个教师创建班级
使用方法: python scripts/init_test_data.py
"""
import asyncio
import sys
import os
import random

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy import select
from core.database import Base
from core.config import settings
from models.user import User
from models.classes import Class, ClassMembership


async def init_test_data():
    """初始化测试数据"""
    # 创建独立引擎
    engine = create_async_engine(settings.DATABASE_URL, echo=True)

    try:
        # 确保表存在
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        AsyncSessionLocal = async_sessionmaker(
            engine, class_=AsyncSession, expire_on_commit=False
        )

        async with AsyncSessionLocal() as session:
            print("🔄 开始初始化测试数据...\n")

            # 1. 创建管理员账号
            print("📝 创建管理员账号...")
            admin_username = "admin"
            admin_phone = "13800001000"
            
            # 检查管理员是否已存在
            result = await session.execute(
                select(User).where(User.username == admin_username)
            )
            existing_admin = result.scalar_one_or_none()
            
            if existing_admin:
                print(f"   ⚠️  管理员账号已存在: {admin_username}")
                admin_user = existing_admin
            else:
                admin_user = User(
                    username=admin_username,
                    phone=admin_phone,
                    password_hash="123456",  # 明文存储
                    real_name="系统管理员",
                    role="admin",
                    status="active"
                )
                session.add(admin_user)
                await session.flush()  # 获取 user_id
                print(f"   ✅ 管理员账号创建成功")
                print(f"      用户名: {admin_username}")
                print(f"      密码: 123456")
                print(f"      手机号: {admin_phone}")
                print(f"      user_id: {admin_user.user_id}\n")

            # 2. 创建3个教师账号
            teachers_data = [
                {"username": "zhangsan", "real_name": "张三", "phone": "13800001001"},
                {"username": "lisi", "real_name": "李四", "phone": "13800001002"},
                {"username": "wangwu", "real_name": "王五", "phone": "13800001003"},
            ]
            
            teacher_users = []
            for teacher_info in teachers_data:
                print(f"📝 创建教师账号: {teacher_info['username']}...")
                
                # 检查教师是否已存在
                result = await session.execute(
                    select(User).where(User.username == teacher_info['username'])
                )
                existing_teacher = result.scalar_one_or_none()
                
                if existing_teacher:
                    print(f"   ⚠️  教师账号已存在: {teacher_info['username']}")
                    teacher_users.append(existing_teacher)
                else:
                    teacher = User(
                        username=teacher_info['username'],
                        phone=teacher_info['phone'],
                        password_hash="123456",  # 明文存储
                        real_name=teacher_info['real_name'],
                        role="teacher",
                        status="active"
                    )
                    session.add(teacher)
                    await session.flush()  # 获取 user_id
                    teacher_users.append(teacher)
                    print(f"   ✅ 教师账号创建成功")
                    print(f"      用户名: {teacher_info['username']}")
                    print(f"      真实姓名: {teacher_info['real_name']}")
                    print(f"      密码: 123456")
                    print(f"      手机号: {teacher_info['phone']}")
                    print(f"      user_id: {teacher.user_id}\n")

            # 3. 为每个教师创建班级
            class_names = [
                "计算机科学2024级1班",
                "软件工程2024级1班",
                "数据科学2024级1班"
            ]
            
            created_classes = []
            for i, teacher in enumerate(teacher_users):
                class_name = class_names[i]
                print(f"📚 为教师 {teacher.real_name} 创建班级: {class_name}...")
                
                # 检查班级是否已存在
                result = await session.execute(
                    select(Class).where(Class.class_name == class_name)
                )
                existing_class = result.scalar_one_or_none()
                
                if existing_class:
                    print(f"   ⚠️  班级已存在: {class_name}")
                    created_classes.append(existing_class)
                else:
                    new_class = Class(
                        class_name=class_name,
                        description=f"{teacher.real_name}老师负责的班级",
                        created_by=teacher.user_id
                    )
                    session.add(new_class)
                    await session.flush()  # 获取 class_id
                    created_classes.append(new_class)
                    print(f"   ✅ 班级创建成功")
                    print(f"      班级名称: {class_name}")
                    print(f"      创建者: {teacher.real_name}")
                    print(f"      class_id: {new_class.class_id}\n")

            # 4. 将教师添加到对应的班级中（class_memberships表）
            for i, (teacher, class_obj) in enumerate(zip(teacher_users, created_classes)):
                print(f"👥 将教师 {teacher.real_name} 添加到班级 {class_obj.class_name}...")
                
                # 检查成员关系是否已存在
                result = await session.execute(
                    select(ClassMembership).where(
                        ClassMembership.class_id == class_obj.class_id,
                        ClassMembership.user_id == teacher.user_id
                    )
                )
                existing_membership = result.scalar_one_or_none()
                
                if existing_membership:
                    print(f"   ⚠️  成员关系已存在")
                else:
                    membership = ClassMembership(
                        class_id=class_obj.class_id,
                        user_id=teacher.user_id,
                        role_in_class="teacher"
                    )
                    session.add(membership)
                    print(f"   ✅ 成员关系创建成功")
                    print(f"      班级: {class_obj.class_name}")
                    print(f"      教师: {teacher.real_name}")
                    print(f"      角色: teacher\n")

            # 提交所有更改
            await session.commit()
            
            print("=" * 60)
            print("✅ 测试数据初始化完成！")
            print("=" * 60)
            print("\n📋 账号信息汇总：")
            print("\n【管理员】")
            print(f"  用户名: admin")
            print(f"  密码: 123456")
            print(f"  角色: admin")
            
            print("\n【教师账号】")
            for teacher in teacher_users:
                print(f"  用户名: {teacher.username}")
                print(f"  真实姓名: {teacher.real_name}")
                print(f"  密码: 123456")
                print(f"  角色: teacher")
                print()
            
            print("【班级信息】")
            for class_obj in created_classes:
                print(f"  班级名称: {class_obj.class_name}")
                print(f"  班级ID: {class_obj.class_id}")
                print()

    except Exception as e:
        print(f"❌ 初始化测试数据失败: {e}")
        import traceback
        traceback.print_exc()
        raise
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(init_test_data())















