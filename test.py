# 获取token的示例
import requests

def get_token():
    login_data = {
        "username": "123",
        "password": "123"
    }
    
    response = requests.post(
        "http://localhost:8000/api/auth/login",
        json=login_data
    )
    
    if response.status_code == 200:
        token = response.json().get("access_token")
        print(f"Token: {token}")
        return token
    else:
        print("登录失败")
        return None