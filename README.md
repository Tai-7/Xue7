# 专注度分析系统

基于 FastAPI 的学生专注度分析平台，支持实时视频流分析、视频上传分析等功能。

## 项目信息

- **框架**: FastAPI
- **Python版本**: 3.13
- **数据库**: MySQL (异步)
- **算法模块**: MediaPipe Face Mesh (实时人脸识别与专注度分析)

## 核心功能

### 1. 用户认证与权限管理
- 用户注册（学生/教师/管理员）
- JWT Token 认证
- 角色权限控制（学生、教师、管理员）

### 2. 专注度分析
- **实时视频分析**: 通过 WebSocket 接收前端视频流，实时分析专注度
- **视频上传分析**: 上传视频文件，生成带分析结果的可视化视频
- **图片分析**: 上传图片进行专注度分析（待实现）

### 3. 数据管理
- 专注度记录查询、统计、图表分析
- 数据导出（CSV/Excel/JSON）
- 文件下载（视频、折线图）

### 4. 班级管理
- 教师管理班级和学生
- 学生注册时选择班级

## 技术架构

```
FastAPIProject/
├── api/                    # API路由
│   ├── common/            # 通用接口（认证、注册）
│   ├── student/           # 学生端接口
│   ├── teacher/           # 教师端接口
│   └── admin/             # 管理员接口
├── core/                   # 核心配置（数据库、安全）
├── models/                 # 数据库模型
├── schemas/                # Pydantic 数据验证
├── services/               # 业务逻辑（视频处理）
├── Real-time Attention/    # 算法模块
└── scripts/                # 工具脚本
```

## 快速开始

### 1. 环境配置

```bash
# 创建虚拟环境
python -m venv FastAPI_env

# 激活虚拟环境
# Windows:
FastAPI_env\Scripts\activate
# Linux/Mac:
source FastAPI_env/bin/activate

# 安装依赖
pip install -r requirements.txt
```

### 2. 数据库配置

在 `.env` 文件中配置数据库连接：

```env
DB_HOST=your_database_host
DB_PORT=3306
DB_USER=your_username
DB_PASSWORD=your_password
DB_NAME=your_database_name
SECRET_KEY=your_secret_key
```

### 3. 初始化数据库

```bash
# 创建数据库表
python scripts/create_tables.py

# 初始化测试数据（可选）
python scripts/init_test_data.py
```

### 4. 下载 MediaPipe 模型文件

MediaPipe 0.10+ 需要单独的模型文件 `face_landmarker.task`。

```bash
# 方法1: 使用脚本下载（推荐）
python scripts/download_mediapipe_model.py

# 方法2: 手动下载
# 访问: https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task
# 保存到: Real-time Attention/face_landmarker.task

# 方法3: 使用 curl (Windows PowerShell)
# curl -Uri "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task" -OutFile "Real-time Attention\face_landmarker.task"
```

**注意**: 模型文件大小约 9-10 MB，只需下载一次。

### 5. 启动服务（局域网访问）

```bash
# 启动服务，允许局域网访问
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

**重要**: 使用 `--host 0.0.0.0` 允许外部访问，否则只能本机访问。

### 6. 获取服务器IP地址

**Windows**:
```cmd
ipconfig
# 查找 "IPv4 地址"，例如: 192.168.1.100
```

**Linux/Mac**:
```bash
ifconfig
# 或
ip addr show
# 查找局域网IP，例如: 192.168.1.100
```

### 7. 前端访问地址

- **API文档**: http://服务器IP:8000/docs
- **API根路径**: http://服务器IP:8000/
- **WebSocket**: ws://服务器IP:8000/ws/video?token=YOUR_TOKEN

**示例**: 如果服务器IP是 `192.168.1.100`，则访问地址为：
- API文档: http://192.168.1.100:8000/docs
- WebSocket: ws://192.168.1.100:8000/ws/video?token=YOUR_TOKEN

## 接口列表

### 认证接口 (`/api/auth`)

| 方法 | 路径 | 说明 | 状态 |
|------|------|------|------|
| POST | `/login` | 用户登录（OAuth2格式） | ✅ |
| POST | `/login/json` | 用户登录（JSON格式） | ✅ |
| POST | `/register` | 用户注册 | ✅ |
| GET | `/me` | 获取当前用户信息 | ✅ |
| POST | `/token/refresh` | 刷新访问令牌 | ✅ |
| GET | `/classes` | 获取班级列表（注册时选择） | ✅ |

### 学生端接口 (`/api/student/records`)

| 方法 | 路径 | 说明 | 状态 |
|------|------|------|------|
| POST | `/upload/image` | 上传图片并分析 | ❌ 待实现 |
| POST | `/upload/video` | 上传视频并分析 | ✅ |
| POST | `/analyze/realtime` | 实时视频分析（已废弃） | ⚠️ 废弃 |
| GET | `` | 获取我的专注度记录列表 | ✅ |
| GET | `/{record_id}` | 获取记录详情 | ✅ |
| GET | `/statistics/summary` | 获取统计摘要 | ✅ |
| GET | `/analysis/chart` | 获取分析图表 | ✅ |
| GET | `/export` | 导出记录数据 | ❌ 待实现 |
| GET | `/{record_id}/download` | 下载记录文件 | ✅ |
| DELETE | `/{record_id}` | 删除记录 | ❌ 待实现 |
| DELETE | `/batch` | 批量删除记录 | ❌ 待实现 |

### 教师端接口 (`/api/teacher`)

| 方法 | 路径 | 说明 | 状态 |
|------|------|------|------|
| GET | `/approvals` | 获取待审批申请 | ✅ |
| POST | `/approvals/{id}/approve` | 批准学生注册 | ✅ |
| POST | `/approvals/{id}/reject` | 拒绝学生注册 | ✅ |
| GET | `/classes` | 获取我管理的班级 | ✅ |
| PUT | `/classes` | 更新班级信息 | ✅ |
| GET | `/classes/members` | 获取班级成员 | ✅ |
| DELETE | `/classes/members/{user_id}` | 移除班级成员 | ✅ |
| GET | `/records` | 获取学生记录列表 | ✅ |
| GET | `/records/{id}` | 获取记录详情 | ✅ |
| GET | `/records/statistics/summary` | 获取统计摘要 | ✅ |
| GET | `/records/analysis/chart` | 获取学生分析图表 | ✅ |

### 管理员接口 (`/api/admin`)

| 方法 | 路径 | 说明 | 状态 |
|------|------|------|------|
| GET | `/approvals` | 获取所有待审批申请 | ✅ |
| POST | `/approvals/{id}/approve` | 批准教师注册 | ✅ |
| POST | `/approvals/{id}/reject` | 拒绝教师注册 | ✅ |
| GET | `/users` | 获取所有用户列表 | ✅ |
| GET | `/users/{id}` | 获取用户详情 | ✅ |
| PUT | `/users/{id}/status` | 更新用户状态 | ✅ |
| DELETE | `/users/{id}` | 删除用户 | ✅ |

### WebSocket 接口

| 路径 | 说明 | 状态 |
|------|------|------|
| `/ws/video?token=TOKEN` | 实时视频流分析 | ✅ |

## 未完成功能

### 学生端接口（待实现）

1. **图片上传分析** (`POST /api/student/records/upload/image`)
   - 功能: 上传图片文件，分析专注度
   - 需要: 文件验证、算法调用、结果保存
   - 状态: 接口已定义，返回 501

2. **数据导出** (`GET /api/student/records/export`)
   - 功能: 导出专注度记录为 CSV/Excel/JSON
   - 需要: 数据查询、格式转换、文件生成
   - 状态: 接口已定义，返回 501

3. **删除记录** (`DELETE /api/student/records/{record_id}`)
   - 功能: 删除单条记录及关联文件
   - 需要: 权限验证、文件删除、数据库删除
   - 状态: 接口已定义，返回 501

4. **批量删除** (`DELETE /api/student/records/batch`)
   - 功能: 批量删除多条记录
   - 需要: 批量验证、批量删除、统计返回
   - 状态: 接口已定义，返回 501

### 其他优化项

5. **文件存储**
   - 当前: 本地文件存储
   - 建议: 迁移到 OSS（阿里云OSS等），提供可访问的 URL

6. **错误处理**
   - 完善异常处理机制
   - 添加详细错误日志

## 前端集成说明

### WebSocket 实时视频分析

```javascript
// 1. 建立WebSocket连接
const token = 'your_jwt_token';
const ws = new WebSocket(`ws://your-server-ip:8000/ws/video?token=${token}`);

// 2. 发送视频帧
ws.onopen = () => {
  // 从摄像头捕获帧并发送
  const canvas = document.createElement('canvas');
  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  const ctx = canvas.getContext('2d');
  ctx.drawImage(video, 0, 0);
  
  const base64Image = canvas.toDataURL('image/jpeg', 0.8);
  ws.send(JSON.stringify({
    type: 'frame',
    data: base64Image
  }));
};

// 3. 接收分析结果
ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  
  if (data.type === 'analysis') {
    // 实时分数更新
    console.log('专注度分数:', data.attention_score);
  } else if (data.type === 'completed') {
    // 分析完成
    console.log('视频URL:', data.video_download_url);
    console.log('折线图URL:', data.chart_download_url);
  }
};
```

### REST API 调用示例

```javascript
// 上传视频
const formData = new FormData();
formData.append('file', videoFile);

const response = await fetch('http://your-server-ip:8000/api/student/records/upload/video', {
  method: 'POST',
  headers: {
    'Authorization': `Bearer ${token}`
  },
  body: formData
});

const result = await response.json();
```

## 配置说明

### 环境变量

在 `.env` 文件中配置：

```env
# 数据库配置
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_password
DB_NAME=studyCodeFromZero

# 安全配置
SECRET_KEY=your-secret-key-change-this-in-production
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# 文件存储
VIDEO_SAVE_DIR=E:\大学\大学作业\大三上\智能软件\Video
MAX_UPLOAD_SIZE=104857600  # 100MB

# 服务器配置（局域网访问）
BASE_URL=http://your-server-ip:8000
```

### 视频保存路径

默认视频保存路径：`E:\大学\大学作业\大三上\智能软件\Video`

可通过环境变量 `VIDEO_SAVE_DIR` 修改。

## 部署注意事项

### 局域网部署

1. **服务器配置**
   - 启动时使用 `--host 0.0.0.0` 允许局域网访问
   - 确保 Windows 防火墙允许 8000 端口（或关闭防火墙进行测试）
   - 确保前端和服务器在同一局域网内

2. **获取服务器IP**
   - Windows: 运行 `ipconfig`，查找 "IPv4 地址"
   - 前端使用该IP地址访问API

3. **网络连接测试**
   ```bash
   # 在前端设备上测试连接
   ping 服务器IP
   curl http://服务器IP:8000/
   ```

### Python 3.13 兼容性

- MediaPipe 0.10+ 支持 Python 3.13
- 如遇 TensorFlow DLL 错误：
  - 安装 Visual C++ Redistributable（最新版本）
  - 下载地址: https://aka.ms/vs/17/release/vc_redist.x64.exe

### 其他配置

- **数据库**: 确保 MySQL 允许连接（本地或远程）
- **文件权限**: 确保视频保存目录有写入权限
- **端口占用**: 确保 8000 端口未被占用

## 开发工具

- **API文档**: 访问 `/docs` 查看 Swagger UI
- **数据库初始化**: `python scripts/create_tables.py`
- **测试数据**: `python scripts/init_test_data.py`
- **模型下载**: `python scripts/download_mediapipe_model.py`

## 依赖说明

主要依赖：
- `fastapi>=0.104.0` - Web框架
- `uvicorn[standard]>=0.24.0` - ASGI服务器
- `sqlalchemy>=2.0.23` - ORM
- `mediapipe>=0.10.0` - 人脸识别算法
- `opencv-python>=4.8.0` - 图像处理
- `numpy>=1.24.0` - 数值计算
- `matplotlib>=3.7.0` - 图表生成

完整依赖列表见 `requirements.txt`。

## 常见问题

### 1. MediaPipe 导入错误

**问题**: `module 'mediapipe' has no attribute 'solutions'`

**解决**: 
- 确保已安装 MediaPipe 0.10+
- 下载 `face_landmarker.task` 模型文件到 `Real-time Attention/` 目录
- 运行 `python scripts/download_mediapipe_model.py`

### 2. TensorFlow DLL 加载失败

**问题**: `DLL load failed while importing _pywrap_tensorflow_internal`

**解决**:
- 安装 Visual C++ Redistributable（最新版本）
- 检查 Python 版本兼容性（建议 3.8-3.11，3.13 可能有问题）

### 3. 摄像头无法打开

**问题**: WebSocket 实时分析时无法打开摄像头

**解决**: 
- 使用 WebSocket 接口，前端采集视频流
- 确保前端有摄像头访问权限

## 项目结构

```
FastAPIProject/
├── api/                    # API路由模块
│   ├── common/            # 通用接口（认证）
│   ├── student/           # 学生端接口
│   ├── teacher/           # 教师端接口
│   └── admin/             # 管理员接口
├── core/                   # 核心配置
│   ├── config.py         # 应用配置
│   ├── database.py       # 数据库连接
│   └── security.py       # 安全工具
├── models/                 # 数据库模型
├── schemas/                # 数据验证模型
├── services/               # 业务逻辑服务
│   └── video_processor.py # 视频处理服务
├── Real-time Attention/    # 算法模块
│   ├── face_landmarks.py  # 人脸识别
│   ├── head_pose.py       # 头部姿态
│   ├── blink_detection.py # 眨眼检测
│   ├── eye_tracking.py    # 眼球追踪
│   ├── attention_score.py # 专注度计算
│   └── visualization.py  # 可视化
├── scripts/                # 工具脚本
│   ├── create_tables.py   # 创建数据库表
│   ├── init_test_data.py  # 初始化测试数据
│   └── download_mediapipe_model.py # 下载模型
├── docs/                   # 文档
│   └── WEBSOCKET_API.md   # WebSocket接口文档
├── main.py                 # 应用入口
├── requirements.txt        # 依赖列表
└── README.md              # 项目说明（本文件）
```

## 许可证

本项目为课程作业项目。

## 联系方式

如有问题，请联系开发团队。

