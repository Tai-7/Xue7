# MediaPipe 模型文件下载说明

由于 MediaPipe 0.10+ 版本需要单独的模型文件，您需要手动下载 `face_landmarker.task` 模型文件。

## 下载方法

### 方法1: 使用浏览器下载（推荐）

1. 访问以下链接：
   ```
   https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task
   ```

2. 下载文件后，保存到以下位置之一：
   - `Real-time Attention/face_landmarker.task` (推荐)
   - `FastAPI_env/Lib/site-packages/mediapipe/tasks/models/face_landmarker.task`
   - `%USERPROFILE%/.mediapipe/models/face_landmarker.task` (Windows)

### 方法2: 使用 Python 脚本下载

运行以下命令：
```bash
python scripts/download_mediapipe_model.py
```

### 方法3: 使用 curl 命令（Windows PowerShell）

```powershell
curl -Uri "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task" -OutFile "Real-time Attention\face_landmarker.task"
```

### 方法4: 使用 wget（如果已安装）

```bash
wget https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task -O "Real-time Attention/face_landmarker.task"
```

## 验证

下载完成后，模型文件大小约为 9-10 MB。您可以通过以下方式验证：

```python
import os
model_path = "Real-time Attention/face_landmarker.task"
if os.path.exists(model_path):
    size_mb = os.path.getsize(model_path) / (1024 * 1024)
    print(f"模型文件已存在，大小: {size_mb:.2f} MB")
else:
    print("模型文件不存在，请重新下载")
```

## 注意事项

- 如果网络无法访问 Google 服务器，请使用代理或 VPN
- 模型文件只需下载一次，之后可以重复使用
- 建议将模型文件放在 `Real-time Attention` 目录下，这样项目可以独立运行







