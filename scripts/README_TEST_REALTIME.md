# 实时视频接口测试脚本使用说明

## 概述

由于Apifox无法测试实时数据流接口，本脚本用于测试实时视频专注度分析接口。

## 功能

- 调用实时视频接口
- 显示接口返回的状态码和响应数据
- 支持通过命令行参数或交互式输入提供token

## 使用方法

### 方法1：直接提供token（推荐）

```bash
python scripts/test_realtime_video.py YOUR_TOKEN_HERE
```

### 方法2：交互式登录

```bash
python scripts/test_realtime_video.py
```

然后按提示输入用户名和密码。

### 方法3：修改脚本中的默认配置

编辑 `scripts/test_realtime_video.py`，修改以下变量：

```python
BASE_URL = "http://localhost:8000"  # 根据实际情况修改
TOKEN = "your_student_token_here"  # 替换为实际的token
```

然后直接运行：

```bash
python scripts/test_realtime_video.py
```

## 获取Token

### 方法1：通过登录接口获取

```bash
curl -X POST "http://localhost:8000/api/common/auth/login" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=your_username&password=your_password"
```

从响应中提取 `access_token` 字段。

### 方法2：使用Apifox

1. 在Apifox中调用登录接口
2. 从响应中复制 `access_token`
3. 使用该token运行测试脚本

## 测试流程

1. **启动FastAPI服务**
   ```bash
   uvicorn main:app --reload
   ```

2. **运行测试脚本**
   ```bash
   python scripts/test_realtime_video.py YOUR_TOKEN
   ```

3. **观察结果**
   - 脚本会发送POST请求到实时视频接口
   - 接口会打开摄像头窗口，显示实时处理画面
   - 关闭窗口后，接口返回结果
   - 脚本会显示返回的状态码和响应数据

## 预期结果

### 成功情况（201状态码）

```json
{
  "record_id": 1,
  "uploader_id": 1,
  "uploader_role": "student",
  "record_type": "realtime_video",
  "file_url": "E:\\大学\\大学作业\\大三上\\智能软件\\Video\\realtime_1_20250101_120000_abc123.mp4",
  "avg_focus_score": 75.5,
  "max_focus_score": 90.0,
  "min_focus_score": 60.0,
  "duration_seconds": 30,
  "analysis_data": {
    "suggestions": ["专注度有提升空间，建议保持良好坐姿，定期休息"],
    ...
  },
  "created_at": "2025-01-01T12:00:00"
}
```

### 失败情况

- **400 Bad Request**: 摄像头无法打开
- **401 Unauthorized**: Token无效或过期
- **500 Internal Server Error**: 服务器内部错误

## 注意事项

1. **摄像头权限**: 确保系统已授予应用摄像头访问权限
2. **摄像头连接**: 确保摄像头已连接并可用
3. **窗口关闭**: 关闭摄像头窗口才会返回结果，请耐心等待
4. **超时设置**: 脚本设置了5分钟超时，如果超过5分钟未返回结果，会提示超时

## 故障排除

### 问题1：无法打开摄像头

**错误信息**: `无法打开摄像头（默认索引0）`

**解决方案**:
- 检查摄像头是否已连接
- 检查是否有其他程序正在使用摄像头
- 检查系统摄像头权限设置

### 问题2：Token无效

**错误信息**: `401 Unauthorized`

**解决方案**:
- 重新获取token
- 检查token是否过期
- 确认使用的是学生账号的token

### 问题3：连接错误

**错误信息**: `连接错误`

**解决方案**:
- 确认FastAPI服务正在运行
- 检查BASE_URL是否正确
- 检查防火墙设置

## 示例输出

```
实时视频接口测试脚本
============================================================
开始测试实时视频接口
============================================================
接口地址: http://localhost:8000/api/student/records/analyze/realtime
请求方法: POST
请求头: {'Authorization': 'Bearer xxx', 'Content-Type': 'application/json'}
请求体: {}
------------------------------------------------------------
提示：接口会打开摄像头窗口，关闭窗口后返回结果
============================================================

正在发送请求...

请求完成，耗时: 45.23 秒
------------------------------------------------------------
状态码: 201
响应头: {'content-type': 'application/json', ...}
------------------------------------------------------------
✅ 接口调用成功！

响应数据:
{
  "record_id": 1,
  "uploader_id": 1,
  ...
}

📊 记录ID: 1
📈 平均专注度: 75.5
📈 最高专注度: 90.0
📈 最低专注度: 60.0
⏱️  录制时长: 30 秒
📁 视频文件: E:\大学\大学作业\大三上\智能软件\Video\realtime_1_20250101_120000_abc123.mp4

============================================================
测试完成
============================================================
```

