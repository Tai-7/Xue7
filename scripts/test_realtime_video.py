"""
测试实时视频接口的脚本
用于模拟Apifox无法测试的实时数据流接口
"""
import json
import sys
import time

# 检查并导入 requests
try:
    import requests
except ImportError:
    print("=" * 60)
    print("❌ 错误: 缺少 requests 库")
    print("=" * 60)
    print("请运行以下命令安装:")
    print("  pip install requests")
    print("=" * 60)
    sys.exit(1)

# API配置
BASE_URL = "http://localhost:8000"  # 根据实际情况修改
API_ENDPOINT = f"{BASE_URL}/api/student/records/analyze/realtime"

# 测试用的token（需要替换为实际的学生token）
# 获取token的方法：先调用登录接口获取token
TOKEN = "your_student_token_here"  # 替换为实际的token


def get_token(username: str, password: str) -> str:
    """
    获取登录token
    
    Args:
        username: 用户名
        password: 密码
    
    Returns:
        token字符串
    """
    login_url = f"{BASE_URL}/api/common/auth/login"
    response = requests.post(
        login_url,
        data={
            "username": username,
            "password": password
        }
    )
    
    if response.status_code == 200:
        data = response.json()
        return data.get("access_token")
    else:
        print(f"登录失败: {response.status_code}")
        print(f"错误信息: {response.text}")
        return None


def test_realtime_video(token: str):
    """
    测试实时视频接口
    
    Args:
        token: 认证token
    """
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    
    # 实时视频接口不需要body参数（根据新的实现）
    # 但为了兼容，可以发送空body
    data = {}
    
    print("=" * 60)
    print("开始测试实时视频接口")
    print("=" * 60)
    print(f"接口地址: {API_ENDPOINT}")
    print(f"请求方法: POST")
    print(f"请求头: {headers}")
    print(f"请求体: {json.dumps(data, indent=2)}")
    print("-" * 60)
    print("提示：接口会打开摄像头窗口，关闭窗口后返回结果")
    print("=" * 60)
    print()
    
    try:
        # 发送请求
        print("正在发送请求...")
        start_time = time.time()
        
        response = requests.post(
            API_ENDPOINT,
            headers=headers,
            json=data,
            timeout=300  # 5分钟超时（因为需要等待用户关闭窗口）
        )
        
        elapsed_time = time.time() - start_time
        
        print(f"\n请求完成，耗时: {elapsed_time:.2f} 秒")
        print("-" * 60)
        print(f"状态码: {response.status_code}")
        print(f"响应头: {dict(response.headers)}")
        print("-" * 60)
        
        if response.status_code == 201:
            print("✅ 接口调用成功！")
            print("\n响应数据:")
            try:
                response_data = response.json()
                print(json.dumps(response_data, indent=2, ensure_ascii=False))
                
                # 提取关键信息
                if "record_id" in response_data:
                    print(f"\n📊 记录ID: {response_data['record_id']}")
                if "avg_focus_score" in response_data:
                    print(f"📈 平均专注度: {response_data['avg_focus_score']}")
                if "max_focus_score" in response_data:
                    print(f"📈 最高专注度: {response_data['max_focus_score']}")
                if "min_focus_score" in response_data:
                    print(f"📈 最低专注度: {response_data['min_focus_score']}")
                if "duration_seconds" in response_data:
                    print(f"⏱️  录制时长: {response_data['duration_seconds']} 秒")
                if "file_url" in response_data:
                    print(f"📁 视频文件: {response_data['file_url']}")
                
            except json.JSONDecodeError:
                print("⚠️  响应不是有效的JSON格式")
                print(f"原始响应: {response.text}")
        else:
            print(f"❌ 接口调用失败！")
            print(f"\n错误信息:")
            try:
                error_data = response.json()
                print(json.dumps(error_data, indent=2, ensure_ascii=False))
            except:
                print(response.text)
    
    except requests.exceptions.Timeout:
        print("❌ 请求超时（超过5分钟）")
        print("提示：请确保摄像头窗口已关闭")
    except requests.exceptions.ConnectionError:
        print("❌ 连接错误")
        print("提示：请确保FastAPI服务正在运行")
    except Exception as e:
        print(f"❌ 发生错误: {str(e)}")
        import traceback
        traceback.print_exc()


def main():
    """主函数"""
    print("实时视频接口测试脚本")
    print("=" * 60)
    
    # 检查是否提供了token
    if len(sys.argv) > 1:
        token = sys.argv[1]
    elif TOKEN != "your_student_token_here":
        token = TOKEN
    else:
        # 尝试从登录获取token
        print("未提供token，尝试登录...")
        username = input("请输入用户名: ")
        password = input("请输入密码: ")
        
        token = get_token(username, password)
        
        if not token:
            print("❌ 无法获取token，退出")
            sys.exit(1)
    
    # 测试接口
    test_realtime_video(token)
    
    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)


if __name__ == "__main__":
    main()

