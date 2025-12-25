"""
WebSocket接口：接收前端视频流进行实时分析
"""
import os
import uuid
import base64
import time
import asyncio
from typing import Optional
from datetime import datetime
from decimal import Decimal

from fastapi import WebSocket, WebSocketDisconnect, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
import cv2 as cv
import numpy as np

from jose import JWTError, jwt
from core.config import settings
from core.database import get_db
from models.user import User
from models.focus_record import FocusRecord
from schemas.focus_record import FocusRecordResponse
from services.video_processor import VideoProcessor


async def websocket_video_analysis(
    websocket: WebSocket,
    token: Optional[str] = None
):
    """
    WebSocket接口：接收前端视频流进行实时专注度分析
    
    - **连接方式**: WebSocket (ws://host/ws/video)
    - **权限要求**: 需要JWT Token（通过查询参数或Header传递）
    - **数据格式**: 
      - 前端发送：base64编码的图片帧（JPEG格式）
      - 后端返回：处理后的帧数据（可选）和分析结果（JSON）
    - **功能说明**:
      - 接收前端摄像头采集的视频帧
      - 实时处理每一帧，计算专注度分数
      - 保存处理后的视频到指定路径
      - 连接关闭时保存分析结果到数据库
    """
    # 认证：从查询参数获取token
    if not token:
        token = websocket.query_params.get("token")
    
    if not token:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    
    # 验证token并获取用户
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        username = payload.get("sub")
        user_id = int(payload.get("user_id"))
        user_role = payload.get("role")
        
        if not username or not user_id or not user_role:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return
        
        # 从数据库获取用户
        from sqlalchemy import select
        from core.database import AsyncSessionLocal
        
        # 创建数据库会话（在整个函数生命周期内使用）
        db = AsyncSessionLocal()
        
        try:
            result = await db.execute(
                select(User).where(
                    (User.user_id == user_id) &
                    (User.username == username) &
                    (User.role == user_role) &
                    (User.status == "active")
                )
            )
            current_user = result.scalar_one_or_none()
            
            if not current_user:
                await db.close()
                await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
                return
            
            # 验证必须是学生
            if current_user.role != "student":
                await db.close()
                await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
                return
        except Exception as e:
            await db.close()
            await websocket.close(code=status.WS_1011_INTERNAL_ERROR)
            return
            
    except (JWTError, ValueError, TypeError) as e:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    
    await websocket.accept()
    
    # 生成输出文件名
    video_save_dir = settings.VIDEO_SAVE_PATH
    os.makedirs(video_save_dir, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    unique_id = str(uuid.uuid4())[:8]
    output_filename = f"realtime_{current_user.user_id}_{timestamp}_{unique_id}.mp4"
    output_video_path = os.path.join(video_save_dir, output_filename)
    
    # 初始化视频处理器
    processor = VideoProcessor()
    
    # 视频写入器（初始化为None，在收到第一帧时初始化）
    out = None
    fps = 30.0  # 默认FPS（初始值，后续会根据实际帧率重新编码）
    width = 640  # 默认宽度
    height = 480  # 默认高度
    
    # 统计数据
    frame_count = 0
    skip_frames = int(2.0 * fps)  # 跳过前2秒的100分数据
    first_frame_time = None  # 第一帧的时间戳
    
    # 保存所有处理后的帧，用于最后用正确的FPS重新编码
    processed_frames_list = []  # 存储所有处理后的帧
    attention_scores_list = []
    start_time = time.time()
    calibration_frames = []
    calibration_frame_count = 10
    
    # 实时折线图数据
    realtime_scores = []
    realtime_times = []
    
    try:
        # 发送连接成功消息
        await websocket.send_json({
            "type": "connected",
            "message": "WebSocket连接成功，开始接收视频流",
            "user_id": current_user.user_id
        })
        
        while True:
            # 接收前端发送的数据
            data = await websocket.receive()
            
            # 处理文本消息（JSON格式，包含base64编码的图片）
            if "text" in data:
                try:
                    message = await websocket.receive_json()
                    
                    # 检查消息类型
                    if message.get("type") == "frame":
                        # 接收base64编码的图片帧
                        frame_base64 = message.get("data")
                        if not frame_base64:
                            continue
                        
                        # 解码base64图片
                        try:
                            # 移除data URL前缀（如果有）
                            if "," in frame_base64:
                                frame_base64 = frame_base64.split(",")[1]
                            
                            frame_bytes = base64.b64decode(frame_base64)
                            nparr = np.frombuffer(frame_bytes, np.uint8)
                            frame = cv.imdecode(nparr, cv.IMREAD_COLOR)
                            
                            if frame is None:
                                continue
                            
                            # 获取帧尺寸（第一帧时初始化视频写入器）
                            if out is None:
                                height, width = frame.shape[:2]
                                first_frame_time = time.time()  # 记录第一帧时间
                                
                                # 使用 H.264 编码器，提供更好的质量和压缩比
                                # 尝试使用 'avc1' (H.264)，如果失败则使用 'mp4v'
                                try:
                                    fourcc = cv.VideoWriter_fourcc(*'avc1')  # H.264 编码器
                                except:
                                    fourcc = cv.VideoWriter_fourcc(*'H264')  # 备用 H.264
                                # 创建视频写入器，使用高质量设置
                                # 初始使用30fps，后续会根据实际帧率动态调整
                                out = cv.VideoWriter(output_video_path, fourcc, fps, (width, height))
                                if not out.isOpened():
                                    # 如果 H.264 不可用，回退到 mp4v
                                    # print("⚠️  H.264 编码器不可用，使用 mp4v")
                                    fourcc = cv.VideoWriter_fourcc(*'mp4v')
                                    out = cv.VideoWriter(output_video_path, fourcc, fps, (width, height))
                                
                                # 重置所有模块
                                processor.head_pose_estimator = processor.head_pose_estimator.__class__(moving_average_window=10)
                                processor.blink_detector = processor.blink_detector.__class__()
                                processor.attention_calculator = processor.attention_calculator.__class__(window_size=30)
                            
                            frame_count += 1
                            current_time = time.time() - start_time
                            
                            # 处理帧
                            processed_frame, data_dict = processor.process_frame(
                                frame,
                                enable_blink=True,
                                auto_calibrate=False
                            )
                            
                            # 视频模式下的校准逻辑
                            if (
                                data_dict
                                and data_dict.get("raw_angles")
                                and processor.head_pose_estimator.initial_pitch is None
                            ):
                                pitch, yaw, roll = data_dict["raw_angles"]
                                calibration_frames.append([pitch, yaw, roll])
                                
                                if len(calibration_frames) >= calibration_frame_count:
                                    avg_pitch = sum(f[0] for f in calibration_frames) / len(calibration_frames)
                                    avg_yaw = sum(f[1] for f in calibration_frames) / len(calibration_frames)
                                    avg_roll = sum(f[2] for f in calibration_frames) / len(calibration_frames)
                                    
                                    processor.head_pose_estimator.calibrate(avg_pitch, avg_yaw, avg_roll)
                            
                            if data_dict:
                                # 记录注意力分数（跳过初始几秒）
                                if frame_count > skip_frames:
                                    attention_score = data_dict.get('attention_score')
                                    if attention_score is not None:
                                        score_float = float(attention_score)
                                        attention_scores_list.append(score_float)
                                        # 更新实时折线图数据
                                        realtime_scores.append(score_float)
                                        realtime_times.append(current_time)
                                        # 只保留最近60秒的数据
                                        if len(realtime_times) > 0 and realtime_times[-1] - realtime_times[0] > 60:
                                            realtime_scores.pop(0)
                                            realtime_times.pop(0)
                                
                                # 注意：processed_frame 已经包含了美颜和所有可视化内容
                                # process_frame 方法内部已经完成了：
                                # 1. 使用原始帧进行特征分析
                                # 2. 应用美颜到显示帧
                                # 3. 在显示帧上绘制所有可视化内容
                            
                            # 保存处理后的帧到列表（用于最后用正确的FPS重新编码）
                            processed_frames_list.append(processed_frame.copy())
                            
                            # 写入输出视频（临时，最后会用正确的FPS重新编码）
                            if out is not None:
                                out.write(processed_frame)
                            
                            # 实时发送处理后的视频帧到前端
                            # 将处理后的帧编码为JPEG格式（质量95，提高清晰度）
                            encode_params = [cv.IMWRITE_JPEG_QUALITY, 100]
                            success, buffer = cv.imencode('.jpg', processed_frame, encode_params)
                            
                            if success:
                                # 编码为base64
                                processed_base64 = base64.b64encode(buffer).decode('utf-8')
                                
                                # 构建返回消息，包含处理后的视频帧和分析结果
                                response_data = {
                                    "type": "processed_frame",
                                    "data": processed_base64,  # base64编码的处理后视频帧
                                    "frame_count": frame_count,
                                    "current_time": current_time
                                }
                                
                                # 如果有分析数据，一并发送
                                if data_dict:
                                    attention_score = data_dict.get('attention_score')
                                    if attention_score is not None:
                                        response_data["attention_score"] = float(attention_score)
                                    
                                    blink_count = data_dict.get('blink_count')
                                    if blink_count is not None:
                                        response_data["blink_count"] = int(blink_count)
                                    
                                    head_pose = data_dict.get('head_pose_data')
                                    if head_pose:
                                        response_data["head_pose"] = {
                                            "pitch": float(head_pose[0]) if len(head_pose) > 0 else None,
                                            "yaw": float(head_pose[1]) if len(head_pose) > 1 else None,
                                            "roll": float(head_pose[2]) if len(head_pose) > 2 else None
                                        }
                                
                                # 发送处理后的视频帧和分析结果
                                await websocket.send_json(response_data)
                            
                            # 定期发送详细分析结果（每30帧发送一次，作为补充信息）
                            if frame_count % 30 == 0 and data_dict:
                                await websocket.send_json({
                                    "type": "analysis",
                                    "attention_score": float(data_dict.get('attention_score', 0)),
                                    "frame_count": frame_count,
                                    "current_time": current_time
                                })
                        
                        except Exception as e:
                            await websocket.send_json({
                                "type": "error",
                                "message": f"处理帧时出错: {str(e)}"
                            })
                            continue
                    
                    elif message.get("type") == "stop":
                        # 前端主动停止
                        break
                    
                except Exception as e:
                    await websocket.send_json({
                        "type": "error",
                        "message": f"解析消息时出错: {str(e)}"
                    })
                    continue
            
            # 处理二进制消息（直接发送的图片字节）
            elif "bytes" in data:
                try:
                    frame_bytes = data["bytes"]
                    nparr = np.frombuffer(frame_bytes, np.uint8)
                    frame = cv.imdecode(nparr, cv.IMREAD_COLOR)
                    
                    if frame is None:
                        continue
                    
                    # 处理逻辑同上（省略重复代码）
                    # ... 可以复用上面的处理逻辑
                    
                except Exception as e:
                    await websocket.send_json({
                        "type": "error",
                        "message": f"处理二进制帧时出错: {str(e)}"
                    })
                    continue
    
    except WebSocketDisconnect:
        # 连接正常断开
        pass
    except Exception as e:
        # 发送错误消息
        try:
            await websocket.send_json({
                "type": "error",
                "message": f"处理过程中出错: {str(e)}"
            })
        except:
            pass
    finally:
        # 清理资源
        if out is not None:
            out.release()
        processor.data_logger.close()
        
        # 计算实际录制时长
        actual_duration = time.time() - start_time
        
        # 计算实际FPS（基于实际接收的帧数和实际经过的时间）
        if frame_count > 0 and actual_duration > 0:
            actual_fps = frame_count / actual_duration
            # print(f"📊 实际统计: 总帧数={frame_count}, 实际时长={actual_duration:.2f}秒, 实际FPS={actual_fps:.2f}")
        else:
            actual_fps = fps  # 如果没有帧，使用默认FPS
        
        # 如果实际FPS与初始FPS差异较大（超过10%），用正确的FPS重新编码视频
        if len(processed_frames_list) > 0 and abs(actual_fps - fps) / fps > 0.1:
            # print(f"🔄 检测到FPS不匹配（初始={fps:.2f}, 实际={actual_fps:.2f}），重新编码视频...")
            try:
                # 重新创建视频文件，使用正确的FPS
                if width > 0 and height > 0:
                    # 尝试使用 H.264 编码器
                    codec_options = ['avc1', 'H264', 'X264', 'mp4v']
                    new_out = None
                    for codec in codec_options:
                        try:
                            fourcc = cv.VideoWriter_fourcc(*codec)
                            new_out = cv.VideoWriter(output_video_path, fourcc, actual_fps, (width, height))
                            if new_out.isOpened():
                                break
                            else:
                                if new_out:
                                    new_out.release()
                                new_out = None
                        except:
                            new_out = None
                            continue
                    
                    # 如果所有编码器都失败，使用默认的 mp4v
                    if new_out is None or not new_out.isOpened():
                        fourcc = cv.VideoWriter_fourcc(*'mp4v')
                        new_out = cv.VideoWriter(output_video_path, fourcc, actual_fps, (width, height))
                    
                    if new_out and new_out.isOpened():
                        # 写入所有帧
                        for frame in processed_frames_list:
                            new_out.write(frame)
                        new_out.release()
                        # print(f"✅ 视频已用正确的FPS ({actual_fps:.2f}) 重新编码")
                    # else:
                    #     print("⚠️  无法创建新的视频写入器，使用原始视频")
                # else:
                #     print("⚠️  视频尺寸无效，无法重新编码")
            except Exception as e:
                # print(f"⚠️  重新编码视频失败: {str(e)}")
                import traceback
                traceback.print_exc()
        
        # 计算统计信息
        if attention_scores_list:
            avg_score = float(np.mean(attention_scores_list))
            max_score = float(np.max(attention_scores_list))
            min_score = float(np.min(attention_scores_list))
        else:
            avg_score = 0.0
            max_score = 0.0
            min_score = 0.0
        
        # 生成折线图（如果有数据）
        chart_image_path = None
        if attention_scores_list:
            chart_dir = os.path.dirname(output_video_path)
            chart_filename = os.path.splitext(os.path.basename(output_video_path))[0] + "_chart.png"
            chart_image_path = os.path.join(chart_dir, chart_filename)
            processor._generate_chart_image(attention_scores_list, int(actual_duration), chart_image_path)
        
        # 生成分析数据
        analysis_data = {
            'total_frames': frame_count,
            'processed_frames': len(attention_scores_list),
            'skipped_frames': skip_frames,
            'fps': actual_fps,  # 使用实际计算的FPS
            'scores_distribution': {
                'count': len(attention_scores_list),
                'scores': attention_scores_list[:100] if len(attention_scores_list) > 100 else attention_scores_list
            },
            'chart_image_path': chart_image_path
        }
        
        # 生成建议
        suggestions = []
        if avg_score < 60:
            suggestions.append("平均专注度较低，建议调整学习环境，减少干扰因素")
        elif avg_score < 80:
            suggestions.append("专注度有提升空间，建议保持良好坐姿，定期休息")
        else:
            suggestions.append("专注度良好，继续保持")
        
        analysis_data['suggestions'] = suggestions
        
        # 保存到数据库
        try:
            file_url = output_video_path  # 暂时使用本地路径
            
            focus_record = FocusRecord(
                uploader_id=current_user.user_id,
                uploader_role='student',
                record_type='realtime_video',
                file_url=file_url,
                avg_focus_score=Decimal(str(round(avg_score, 2))),
                max_focus_score=Decimal(str(round(max_score, 2))),
                min_focus_score=Decimal(str(round(min_score, 2))),
                duration_seconds=int(actual_duration),
                analysis_data=analysis_data
            )
            
            db.add(focus_record)
            await db.commit()
            await db.refresh(focus_record)
            
            # 生成可访问的URL（使用下载接口）
            # 从WebSocket连接信息中获取host，如果没有则使用配置或默认值
            try:
                # 尝试从WebSocket的headers中获取host信息
                host = websocket.headers.get("host", "")
                if host:
                    # 判断是ws还是wss，转换为http或https
                    if "wss" in str(websocket.url) or websocket.url.scheme == "wss":
                        base_url = f"https://{host}"
                    else:
                        base_url = f"http://{host}"
                else:
                    base_url = os.getenv("BASE_URL", "http://localhost:8000")
            except Exception as e:
                # 如果获取失败，使用环境变量或默认值
                base_url = os.getenv("BASE_URL", "http://localhost:8000")
            
            video_download_url = f"{base_url}/api/student/records/{focus_record.record_id}/download?file_type=video"
            chart_download_url = f"{base_url}/api/student/records/{focus_record.record_id}/download?file_type=chart" if chart_image_path else None
            
            # 发送最终结果
            try:
                result_data = {
                    "type": "completed",
                    "record_id": focus_record.record_id,
                    "avg_focus_score": float(avg_score),
                    "max_focus_score": float(max_score),
                    "min_focus_score": float(min_score),
                    "duration_seconds": int(actual_duration),
                    "file_url": file_url,  # 本地路径
                    "video_download_url": video_download_url,  # 可访问的视频下载URL
                    "chart_image_path": chart_image_path,  # 本地路径
                    "chart_download_url": chart_download_url,  # 可访问的折线图下载URL
                    "message": "分析完成，结果已保存"
                }
                await websocket.send_json(result_data)
            except Exception as e:
                # 即使发送失败，也不影响数据保存
                pass
            
        except Exception as e:
            # 如果保存失败，删除已创建的文件
            if os.path.exists(output_video_path):
                try:
                    os.remove(output_video_path)
                except:
                    pass
            raise
        finally:
            # 关闭数据库会话
            try:
                await db.close()
            except:
                pass

