# WebSocket 实时视频分析接口文档

## 接口说明

已提供 WebSocket 接口用于接收前端视频流进行实时专注度分析。

## 接口地址

```
ws://your-host/ws/video?token=YOUR_JWT_TOKEN
```

## 认证方式

- **方式1（推荐）**: 在连接URL的查询参数中传递JWT Token
  ```
  ws://host/ws/video?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
  ```

- **方式2**: 如果WebSocket客户端支持，可以在连接时通过Header传递（需要客户端支持）

## 数据格式

### 前端发送数据格式

#### 1. 发送视频帧（JSON格式）
```json
{
  "type": "frame",
  "data": "base64_encoded_image_data"
}
```

- `type`: 固定为 `"frame"`
- `data`: base64编码的图片数据（JPEG格式）
  - 可以是纯base64字符串
  - 也可以是data URL格式（会自动提取base64部分）：`data:image/jpeg;base64,/9j/4AAQSkZJRg...`

#### 2. 主动停止分析
```json
{
  "type": "stop"
}
```

### 后端返回数据格式

#### 1. 连接成功
```json
{
  "type": "connected",
  "message": "WebSocket连接成功，开始接收视频流",
  "user_id": 123
}
```

#### 2. 处理后的视频帧（实时发送，每帧都返回）
```json
{
  "type": "processed_frame",
  "data": "base64_encoded_processed_image",
  "frame_count": 150,
  "current_time": 5.0,
  "attention_score": 85.5,
  "blink_count": 12,
  "head_pose": {
    "pitch": 2.3,
    "yaw": -1.5,
    "roll": 0.8
  }
}
```

- `type`: 固定为 `"processed_frame"`
- `data`: base64编码的处理后视频帧（JPEG格式，包含专注度标注信息）
- `frame_count`: 当前帧序号
- `current_time`: 当前时间（秒）
- `attention_score`: 当前专注度分数（可选）
- `blink_count`: 眨眼计数（可选）
- `head_pose`: 头部姿态数据（可选，包含pitch、yaw、roll）

**注意**: 每帧都会返回处理后的视频帧，前端可以直接显示这个base64图片来展示实时分析结果。

#### 3. 详细分析结果（每30帧发送一次，作为补充信息）
```json
{
  "type": "analysis",
  "attention_score": 85.5,
  "frame_count": 900,
  "current_time": 30.5
}
```

#### 4. 分析完成（连接关闭时）
```json
{
  "type": "completed",
  "record_id": 456,
  "avg_focus_score": 82.3,
  "max_focus_score": 95.0,
  "min_focus_score": 65.0,
  "duration_seconds": 120,
  "message": "分析完成，结果已保存"
}
```

#### 5. 错误消息
```json
{
  "type": "error",
  "message": "错误描述信息"
}
```

## 前端实现示例（JavaScript）

```javascript
// 1. 建立WebSocket连接
const token = 'your_jwt_token_here';
const ws = new WebSocket(`ws://localhost:8000/ws/video?token=${token}`);

// 2. 连接成功
ws.onopen = () => {
  console.log('WebSocket连接已建立');
};

// 3. 接收消息
ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  
  switch(data.type) {
    case 'connected':
      console.log('连接成功:', data.message);
      break;
    case 'processed_frame':
      // 实时接收处理后的视频帧
      const processedImage = new Image();
      processedImage.src = 'data:image/jpeg;base64,' + data.data;
      
      // 显示处理后的视频帧（例如在canvas上）
      const canvas = document.getElementById('processedCanvas');
      const ctx = canvas.getContext('2d');
      processedImage.onload = () => {
        canvas.width = processedImage.width;
        canvas.height = processedImage.height;
        ctx.drawImage(processedImage, 0, 0);
      };
      
      // 更新专注度分数显示
      if (data.attention_score !== undefined) {
        updateAttentionScore(data.attention_score);
      }
      
      // 更新其他信息（眨眼次数、头部姿态等）
      if (data.blink_count !== undefined) {
        updateBlinkCount(data.blink_count);
      }
      break;
    case 'analysis':
      console.log('详细分析结果:', data.attention_score);
      // 更新UI显示分数（作为补充信息）
      updateAttentionScore(data.attention_score);
      break;
    case 'completed':
      console.log('分析完成:', data);
      // 显示最终结果
      showFinalResult(data);
      break;
    case 'error':
      console.error('错误:', data.message);
      break;
  }
};

// 4. 发送视频帧
function sendVideoFrame(videoElement) {
  // 从video元素捕获帧
  const canvas = document.createElement('canvas');
  canvas.width = videoElement.videoWidth;
  canvas.height = videoElement.videoHeight;
  const ctx = canvas.getContext('2d');
  ctx.drawImage(videoElement, 0, 0);
  
  // 转换为base64
  const base64Image = canvas.toDataURL('image/jpeg', 0.8);
  
  // 发送到服务器
  ws.send(JSON.stringify({
    type: 'frame',
    data: base64Image
  }));
}

// 5. 使用摄像头
navigator.mediaDevices.getUserMedia({ video: true })
  .then(stream => {
    const video = document.createElement('video');
    video.srcObject = stream;
    video.play();
    
    // 每33ms发送一帧（约30fps）
    setInterval(() => {
      if (ws.readyState === WebSocket.OPEN) {
        sendVideoFrame(video);
      }
    }, 33);
  })
  .catch(err => {
    console.error('无法访问摄像头:', err);
  });

// 6. 主动停止
function stopAnalysis() {
  ws.send(JSON.stringify({ type: 'stop' }));
  ws.close();
}

// 7. 连接关闭
ws.onclose = () => {
  console.log('WebSocket连接已关闭');
};

// 8. 错误处理
ws.onerror = (error) => {
  console.error('WebSocket错误:', error);
};
```

## 注意事项

1. **Token有效期**: 确保JWT Token未过期，否则连接会被拒绝
2. **帧率控制**: 建议前端控制发送频率，建议30fps（每33ms一帧）
3. **图片质量**: 
   - 前端发送：建议使用JPEG格式，质量设置为0.7-0.9，平衡质量和传输速度
   - 后端返回：处理后的视频帧使用JPEG格式，质量85，已优化压缩
4. **实时视频流**: 
   - 后端会实时返回处理后的视频帧（每帧都返回）
   - 前端可以直接显示返回的base64图片来展示实时分析结果
   - 处理后的视频帧包含专注度分数、眨眼计数、头部姿态等标注信息
5. **连接管理**: 
   - 前端关闭连接时，后端会自动保存分析结果
   - 可以发送 `{"type": "stop"}` 主动停止分析
6. **错误处理**: 建议实现重连机制，处理网络中断等情况
7. **性能优化**: 
   - 后端使用JPEG压缩（质量85）减少传输数据量
   - 建议前端控制发送帧率，避免网络拥塞

## 已废弃的接口

原来的 `POST /api/student/records/analyze/realtime` 接口已标记为废弃，因为它在服务器端打开摄像头，无法采集学生端的画面。请使用新的WebSocket接口。

## 功能说明

- ✅ 接收前端摄像头采集的视频流
- ✅ 实时处理每一帧，计算专注度分数
- ✅ **实时返回处理后的视频帧**（包含专注度标注信息）
- ✅ 保存处理后的视频到指定路径
- ✅ 生成折线图（PNG格式）
- ✅ 连接关闭时自动保存分析结果到数据库
- ✅ 支持实时返回分析结果（每帧返回处理后的视频帧，每30帧返回详细分析数据）
- ✅ 支持主动停止分析

## 返回的数据结构

分析完成后，会在数据库中创建一条 `FocusRecord` 记录，包含：
- `record_id`: 记录ID
- `avg_focus_score`: 平均专注度分数
- `max_focus_score`: 最高专注度分数
- `min_focus_score`: 最低专注度分数
- `duration_seconds`: 录制时长（秒）
- `file_url`: 处理后的视频文件路径
- `analysis_data`: 详细分析数据（包含折线图路径、建议等）


