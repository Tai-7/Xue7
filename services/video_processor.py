"""
视频处理服务模块
封装算法代码，用于处理视频和实时视频流
"""
import os
import sys
import cv2 as cv
import numpy as np
from typing import Dict, List, Optional, Tuple
from decimal import Decimal
from datetime import datetime

# 添加算法模块路径
algorithm_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "Real-time Attention")
if algorithm_path not in sys.path:
    sys.path.insert(0, algorithm_path)

# 导入算法模块（延迟导入，在实际使用时才导入）
# 注意：mediapipe 的 solutions 是延迟加载的，不需要在导入时检查
try:
    from face_landmarks import FaceLandmarksProcessor
    from head_pose import HeadPoseEstimator
    from blink_detection import BlinkDetector
    from eye_tracking import EyeTracker
    from attention_score import AttentionScoreCalculator
    from visualization import Visualizer
    from data_logger import DataLogger
except (ImportError, AttributeError) as e:
    error_msg = str(e)
    if 'mediapipe' in error_msg.lower() or 'mp' in error_msg.lower() or 'face_landmarker' in error_msg.lower() or '模型文件' in error_msg:
        raise ImportError(
            f"无法导入算法模块（MediaPipe 相关问题）: {error_msg}\n\n"
            "解决方案：\n"
            "1. 如果提示缺少模型文件，请下载 face_landmarker.task 模型文件\n"
            "   参考: README_MEDIAPIPE_MODEL.md\n"
            "   或运行: python scripts/download_mediapipe_model.py\n\n"
            "2. 如果 MediaPipe 版本不兼容，请确保已安装 mediapipe 0.10+\n"
            "   运行: pip install --upgrade mediapipe\n\n"
            "3. 如果仍有问题，请检查网络连接（下载模型需要访问 Google 服务器）"
        ) from e
    else:
        raise ImportError(
            f"无法导入算法模块: {error_msg}\n"
            "请确保 'Real-time Attention' 文件夹存在且包含所有必要的算法文件"
        ) from e


class VideoProcessor:
    """视频处理器，封装算法逻辑"""

    def __init__(self):
        """初始化所有算法模块"""
        self.face_processor = FaceLandmarksProcessor()
        self.head_pose_estimator = HeadPoseEstimator(moving_average_window=10)
        self.blink_detector = BlinkDetector()
        self.eye_tracker = EyeTracker()
        self.attention_calculator = AttentionScoreCalculator(window_size=30)
        self.visualizer = Visualizer()
        self.data_logger = DataLogger()
    
    def _draw_realtime_chart(
        self, 
        scores_history: List[float], 
        times_history: List[float],
        chart_width: int = 640,
        chart_height: int = 360
    ) -> np.ndarray:
        """
        绘制实时折线图
        
        Args:
            scores_history: 专注度分数历史列表
            times_history: 时间历史列表（秒）
            chart_width: 图表宽度
            chart_height: 图表高度
        
        Returns:
            绘制好的图表图像（BGR格式）
        """
        if not scores_history or not times_history:
            # 返回空白图表
            chart = np.ones((chart_height, chart_width, 3), dtype=np.uint8) * 255
            cv.putText(chart, "Waiting for data...", (10, chart_height // 2), 
                      cv.FONT_HERSHEY_SIMPLEX, 0.7, (128, 128, 128), 2)
            return chart
        
        # 创建空白图表
        chart = np.ones((chart_height, chart_width, 3), dtype=np.uint8) * 255
        
        # 设置边距
        margin_left = 60
        margin_right = 20
        margin_top = 20
        margin_bottom = 40
        plot_width = chart_width - margin_left - margin_right
        plot_height = chart_height - margin_top - margin_bottom
        
        # 计算数据范围
        if len(scores_history) > 0:
            min_score = max(0, min(scores_history) - 5)
            max_score = min(100, max(scores_history) + 5)
            if max_score - min_score < 10:
                min_score = max(0, min_score - 10)
                max_score = min(100, max_score + 10)
        else:
            min_score = 0
            max_score = 100
        
        time_range = times_history[-1] - times_history[0] if len(times_history) > 1 else 1.0
        if time_range < 1.0:
            time_range = 1.0
        
        # 绘制坐标轴
        # Y轴（分数）
        cv.line(chart, (margin_left, margin_top), 
                (margin_left, chart_height - margin_bottom), (0, 0, 0), 2)
        # X轴（时间）
        cv.line(chart, (margin_left, chart_height - margin_bottom), 
                (chart_width - margin_right, chart_height - margin_bottom), (0, 0, 0), 2)
        
        # 绘制Y轴标签（分数）
        for i in range(0, 101, 20):
            y_pos = chart_height - margin_bottom - int((i - min_score) / (max_score - min_score) * plot_height)
            if margin_top <= y_pos <= chart_height - margin_bottom:
                cv.putText(chart, str(i), (5, y_pos + 5), 
                          cv.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1)
                cv.line(chart, (margin_left - 5, y_pos), (margin_left, y_pos), (200, 200, 200), 1)
        
        # 绘制X轴标签（时间）
        if len(times_history) > 1:
            num_labels = 5
            for i in range(num_labels + 1):
                x_pos = margin_left + int(i / num_labels * plot_width)
                time_val = times_history[0] + i / num_labels * time_range
                label = f"{time_val:.1f}s"
                cv.putText(chart, label, (x_pos - 20, chart_height - margin_bottom + 20), 
                          cv.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1)
                cv.line(chart, (x_pos, chart_height - margin_bottom), 
                       (x_pos, chart_height - margin_bottom + 5), (200, 200, 200), 1)
        
        # 绘制折线图
        if len(scores_history) > 1:
            points = []
            for i in range(len(scores_history)):
                x = margin_left + int((times_history[i] - times_history[0]) / time_range * plot_width)
                y = chart_height - margin_bottom - int((scores_history[i] - min_score) / (max_score - min_score) * plot_height)
                points.append((x, y))
            
            # 绘制折线
            for i in range(len(points) - 1):
                color = (0, 255, 0) if scores_history[i] >= 70 else (0, 165, 255) if scores_history[i] >= 50 else (0, 0, 255)
                cv.line(chart, points[i], points[i + 1], color, 2)
            
            # 绘制数据点
            for i, (x, y) in enumerate(points):
                color = (0, 255, 0) if scores_history[i] >= 70 else (0, 165, 255) if scores_history[i] >= 50 else (0, 0, 255)
                cv.circle(chart, (x, y), 3, color, -1)
        
        # 绘制标题和标签
        cv.putText(chart, "Attention Score", (margin_left + 10, 15), 
                  cv.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)
        cv.putText(chart, "Time (s)", (chart_width // 2 - 40, chart_height - 5), 
                  cv.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)
        
        # 显示当前分数（如果有）
        if scores_history:
            current_score = scores_history[-1]
            score_text = f"Current: {current_score:.1f}"
            color = (0, 255, 0) if current_score >= 70 else (0, 165, 255) if current_score >= 50 else (0, 0, 255)
            cv.putText(chart, score_text, (chart_width - 150, 15), 
                      cv.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
        
        return chart
    
    def _generate_chart_image(
        self,
        scores_list: List[float],
        duration_seconds: int,
        output_path: str
    ) -> str:
        """
        生成折线图并保存为图片
        
        Args:
            scores_list: 专注度分数列表
            duration_seconds: 视频时长（秒）
            output_path: 输出图片路径
        
        Returns:
            保存的图片路径
        """
        try:
            import matplotlib
            matplotlib.use('Agg')  # 使用非交互式后端
            import matplotlib.pyplot as plt
            import matplotlib.font_manager as fm
            
            # 设置中文字体（避免中文乱码）
            plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS']
            plt.rcParams['axes.unicode_minus'] = False
            
            # 生成时间轴
            if duration_seconds > 0 and len(scores_list) > 0:
                time_points = [i * duration_seconds / len(scores_list) for i in range(len(scores_list))]
            else:
                time_points = list(range(len(scores_list)))
            
            # 创建图表
            fig, ax = plt.subplots(figsize=(10, 6))
            
            # 绘制折线图
            if len(scores_list) > 0:
                # 根据分数设置颜色
                colors = ['green' if s >= 70 else 'orange' if s >= 50 else 'red' for s in scores_list]
                ax.plot(time_points, scores_list, linewidth=2, alpha=0.7, color='blue')
                ax.scatter(time_points, scores_list, c=colors, s=20, alpha=0.8, zorder=5)
            
            # 设置标题和标签
            ax.set_xlabel('Time (seconds)', fontsize=12)
            ax.set_ylabel('Attention Score', fontsize=12)
            ax.set_title('Attention Score Over Time', fontsize=14, fontweight='bold')
            
            # 设置Y轴范围
            ax.set_ylim(0, 100)
            ax.set_xlim(0, max(time_points) if time_points else 1)
            
            # 添加网格
            ax.grid(True, alpha=0.3, linestyle='--')
            
            # 添加平均线
            if len(scores_list) > 0:
                avg_score = np.mean(scores_list)
                ax.axhline(y=avg_score, color='red', linestyle='--', linewidth=1.5, 
                          label=f'Average: {avg_score:.1f}')
                ax.legend()
            
            # 保存图片
            plt.tight_layout()
            plt.savefig(output_path, dpi=150, bbox_inches='tight')
            plt.close()
            
            return output_path
        except ImportError:
            # 如果matplotlib不可用，使用OpenCV生成简单图表
            return self._generate_chart_image_opencv(scores_list, duration_seconds, output_path)
    
    def _generate_chart_image_opencv(
        self,
        scores_list: List[float],
        duration_seconds: int,
        output_path: str
    ) -> str:
        """
        使用OpenCV生成折线图（matplotlib不可用时的备选方案）
        
        Args:
            scores_list: 专注度分数列表
            duration_seconds: 视频时长（秒）
            output_path: 输出图片路径
        
        Returns:
            保存的图片路径
        """
        chart_width = 1200
        chart_height = 600
        
        # 创建空白图表
        chart = np.ones((chart_height, chart_width, 3), dtype=np.uint8) * 255
        
        if not scores_list:
            cv.putText(chart, "No data available", (chart_width // 2 - 100, chart_height // 2), 
                      cv.FONT_HERSHEY_SIMPLEX, 1, (128, 128, 128), 2)
            cv.imwrite(output_path, chart)
            return output_path
        
        # 设置边距
        margin_left = 80
        margin_right = 40
        margin_top = 40
        margin_bottom = 60
        plot_width = chart_width - margin_left - margin_right
        plot_height = chart_height - margin_top - margin_bottom
        
        # 生成时间轴
        if duration_seconds > 0:
            time_points = [i * duration_seconds / len(scores_list) for i in range(len(scores_list))]
        else:
            time_points = list(range(len(scores_list)))
        
        # 计算数据范围
        min_score = max(0, min(scores_list) - 5)
        max_score = min(100, max(scores_list) + 5)
        if max_score - min_score < 10:
            min_score = max(0, min_score - 10)
            max_score = min(100, max_score + 10)
        
        time_range = max(time_points) - min(time_points) if len(time_points) > 1 else 1.0
        
        # 绘制坐标轴
        cv.line(chart, (margin_left, margin_top), 
                (margin_left, chart_height - margin_bottom), (0, 0, 0), 3)
        cv.line(chart, (margin_left, chart_height - margin_bottom), 
                (chart_width - margin_right, chart_height - margin_bottom), (0, 0, 0), 3)
        
        # 绘制Y轴标签
        for i in range(0, 101, 10):
            y_pos = chart_height - margin_bottom - int((i - min_score) / (max_score - min_score) * plot_height)
            if margin_top <= y_pos <= chart_height - margin_bottom:
                cv.putText(chart, str(i), (margin_left - 50, y_pos + 5), 
                          cv.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)
                cv.line(chart, (margin_left - 10, y_pos), (margin_left, y_pos), (200, 200, 200), 1)
        
        # 绘制X轴标签
        num_labels = 10
        for i in range(num_labels + 1):
            x_pos = margin_left + int(i / num_labels * plot_width)
            time_val = min(time_points) + i / num_labels * time_range
            label = f"{time_val:.1f}"
            cv.putText(chart, label, (x_pos - 20, chart_height - margin_bottom + 30), 
                      cv.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)
        
        # 绘制折线图
        points = []
        for i in range(len(scores_list)):
            x = margin_left + int((time_points[i] - min(time_points)) / time_range * plot_width)
            y = chart_height - margin_bottom - int((scores_list[i] - min_score) / (max_score - min_score) * plot_height)
            points.append((x, y))
        
        # 绘制折线
        for i in range(len(points) - 1):
            color = (0, 255, 0) if scores_list[i] >= 70 else (0, 165, 255) if scores_list[i] >= 50 else (0, 0, 255)
            cv.line(chart, points[i], points[i + 1], color, 3)
        
        # 绘制数据点
        for i, (x, y) in enumerate(points):
            color = (0, 255, 0) if scores_list[i] >= 70 else (0, 165, 255) if scores_list[i] >= 50 else (0, 0, 255)
            cv.circle(chart, (x, y), 4, color, -1)
        
        # 绘制平均线
        if len(scores_list) > 0:
            avg_score = np.mean(scores_list)
            avg_y = chart_height - margin_bottom - int((avg_score - min_score) / (max_score - min_score) * plot_height)
            cv.line(chart, (margin_left, avg_y), (chart_width - margin_right, avg_y), 
                   (0, 0, 255), 2, cv.LINE_AA)
            avg_text = f"Avg: {avg_score:.1f}"
            cv.putText(chart, avg_text, (chart_width - margin_right - 100, avg_y - 10), 
                      cv.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
        
        # 绘制标题
        cv.putText(chart, "Attention Score Over Time", (chart_width // 2 - 150, 25), 
                  cv.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 2)
        cv.putText(chart, "Time (seconds)", (chart_width // 2 - 60, chart_height - 10), 
                  cv.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)
        
        # 保存图片
        cv.imwrite(output_path, chart)
        return output_path
    
    def process_frame(
        self, 
        frame: np.ndarray, 
        enable_blink: bool = True,
        auto_calibrate: bool = True
    ) -> Tuple[np.ndarray, Optional[Dict]]:
        """
        处理单帧图像
        
        数据流拆分：
        - frame_raw: 原始帧，用于所有特征分析（人脸关键点、眨眼、头姿、注意力等）
        - frame_show: 显示帧，用于美颜处理和可视化绘制
        
        Args:
            frame: 输入帧（BGR格式）
            enable_blink: 是否启用眨眼检测
            auto_calibrate: 是否自动校准（视频处理时设为False，手动校准）
        
        Returns:
            processed_frame: 处理后的显示帧（包含美颜和可视化）
            data_dict: 包含处理数据的字典，如果没有检测到面部则返回None
        """
        # ===== 数据流拆分：保存原始帧用于分析 =====
        frame_raw = frame.copy()  # 原始帧，用于所有分析算法
        
        # 转换为RGB格式（用于MediaPipe处理）
        rgb_frame = cv.cvtColor(frame_raw, cv.COLOR_BGR2RGB)
        img_h, img_w = frame_raw.shape[:2]
        
        # ===== 使用原始帧进行所有特征分析 =====
        # 处理面部特征点（使用原始帧）
        results = self.face_processor.process_frame(rgb_frame)
        
        if results.multi_face_landmarks:
            landmarks = results.multi_face_landmarks[0]
            
            # 提取2D和3D特征点（基于原始帧）
            mesh_points = self.face_processor.extract_2d_landmarks(landmarks, img_w, img_h)
            mesh_points_3D = self.face_processor.extract_3d_landmarks(landmarks)
            
            # 获取眼睛中心（基于原始帧）
            center_left, center_right, l_radius, r_radius = self.face_processor.get_eye_centers(mesh_points)
            l_cx, l_cy = center_left
            r_cx, r_cy = center_right
            
            # 计算虹膜相对位置（基于原始帧）
            l_dx, l_dy, r_dx, r_dy = self.eye_tracker.calculate_relative_positions(
                mesh_points, center_left, center_right
            )
            
            # 检测眨眼（基于原始帧）
            blink_count = 0
            if enable_blink:
                self.blink_detector.detect_blink(mesh_points_3D)
                blink_count = self.blink_detector.get_blink_count()
            
            # 头部姿态估计（基于原始帧）
            head_pose_data = None
            face_direction = None
            raw_angles = None
            
            # 使用主要方法估计头部姿态（基于原始帧）
            pitch, yaw, roll = self.head_pose_estimator.estimate_head_pose(
                mesh_points, (img_h, img_w)
            )
            pitch, yaw, roll = self.head_pose_estimator.get_smoothed_angles(pitch, yaw, roll)
            
            # 校准处理
            raw_angles = (pitch, yaw, roll)
            if auto_calibrate and self.head_pose_estimator.initial_pitch is None:
                self.head_pose_estimator.calibrate(pitch, yaw, roll)
            
            # 调整角度（如果已校准，则使用调整后的角度；否则使用原始角度）
            if self.head_pose_estimator.calibrated:
                pitch, yaw, roll = self.head_pose_estimator.get_adjusted_angles(pitch, yaw, roll)
            head_pose_data = (pitch, yaw, roll)
            
            # 使用当前角度判断面部朝向
            face_direction = self.head_pose_estimator.get_face_direction(pitch, yaw, roll)
            
            # 计算注意力分数（基于原始帧的分析结果）
            attention_scores = self.attention_calculator.calculate_attention_score(
                head_pose_data, blink_count, l_dx, l_dy, r_dx, r_dy
            )
            attention_score = attention_scores['total_score']
            
            # ===== 创建显示帧并应用美颜 =====
            frame_show = frame_raw.copy()  # 显示帧，从原始帧复制
            
            # 应用美颜滤镜（只作用在显示帧上）
            # 使用 try-except 确保美颜处理失败不影响分析结果
            try:
                frame_show = self.visualizer.apply_beauty_filter(frame_show)
            except Exception as e:
                # 美颜处理失败，使用原始显示帧，不影响分析结果
                # 可以在这里记录日志，但不抛出异常
                pass
            
            # ===== 在显示帧上绘制可视化内容 =====
            # 注意：已取消人脸绿色点和眼睛紫色圆圈的可视化
            # self.visualizer.draw_all_landmarks(frame_show, mesh_points)  # 已禁用：人脸绿色点
            # self.visualizer.draw_eye_features(  # 已禁用：眼睛紫色圆圈
            #     frame_show, mesh_points, center_left, center_right, l_radius, r_radius
            # )
            
            # 应用贴图（替换原来的紫色眼球圆圈）
            try:
                frame_show = self.visualizer.apply_stickers(
                    frame_show,
                    mesh_points,
                    center_left,
                    center_right,
                    l_radius,
                    r_radius
                )
            except Exception as e:
                # 贴图处理失败，使用原始显示帧，不影响分析结果
                # 打印错误信息以便调试
                print(f"⚠️  贴图应用失败: {str(e)}")
                import traceback
                traceback.print_exc()
            
            # 绘制头部朝向文字（在美颜后的显示帧上）
            if face_direction:
                self.visualizer.draw_head_pose_direction(frame_show, face_direction, img_w)
            
            # 绘制屏幕数据（在美颜后的显示帧上）
            self.visualizer.draw_on_screen_data(
                frame_show, blink_count, head_pose_data, is_recording=True,
                attention_score=attention_score, attention_scores=attention_scores
            )
            
            # 准备返回数据
            data_dict = {
                'l_cx': l_cx, 'l_cy': l_cy,
                'r_cx': r_cx, 'r_cy': r_cy,
                'l_dx': l_dx, 'l_dy': l_dy,
                'r_dx': r_dx, 'r_dy': r_dy,
                'blink_count': blink_count,
                'head_pose_data': head_pose_data,
                'attention_score': attention_score,
                'attention_scores': attention_scores,
                'raw_angles': raw_angles
            }
            
            # 返回美颜和可视化后的显示帧
            return frame_show, data_dict
        
        # 如果没有检测到面部，仍然应用美颜到显示帧
        frame_show = frame_raw.copy()
        try:
            frame_show = self.visualizer.apply_beauty_filter(frame_show)
        except Exception:
            # 美颜处理失败，使用原始显示帧
            pass
        return frame_show, None
    
    def process_video(
        self, 
        input_video_path: str, 
        output_video_path: str,
        skip_initial_seconds: float = 2.0
    ) -> Dict:
        """
        处理视频文件
        
        Args:
            input_video_path: 输入视频文件路径
            output_video_path: 输出视频文件路径
            skip_initial_seconds: 跳过初始几秒的数据（用于剔除初始100分）
        
        Returns:
            dict: 包含处理结果的字典
                - avg_focus_score: 平均专注度分数
                - max_focus_score: 最高专注度分数
                - min_focus_score: 最低专注度分数
                - duration_seconds: 视频时长（秒）
                - attention_scores_list: 所有帧的分数列表
                - analysis_data: 详细分析数据
        """
        if not os.path.exists(input_video_path):
            raise FileNotFoundError(f"视频文件不存在: {input_video_path}")
        
        # 打开视频文件
        cap = cv.VideoCapture(input_video_path)
        
        # 获取视频属性
        fps = cap.get(cv.CAP_PROP_FPS)
        if fps <= 0:
            fps = 30.0  # 默认30fps
        fps = int(fps)
        width = int(cap.get(cv.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv.CAP_PROP_FRAME_HEIGHT))
        total_frames = int(cap.get(cv.CAP_PROP_FRAME_COUNT))
        duration = total_frames / fps if fps > 0 else 0
        
        # 确保输出目录存在
        output_dir = os.path.dirname(output_video_path)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir, exist_ok=True)
        
        # 创建输出视频文件
        fourcc = cv.VideoWriter_fourcc(*'mp4v')
        out = cv.VideoWriter(output_video_path, fourcc, fps, (width, height))
        
        # 重置所有模块
        self.head_pose_estimator = HeadPoseEstimator(moving_average_window=10)
        self.blink_detector = BlinkDetector()
        self.attention_calculator = AttentionScoreCalculator(window_size=30)
        
        frame_count = 0
        calibration_frames = []
        calibration_frame_count = 10
        attention_scores_list = []
        skip_frames = int(skip_initial_seconds * fps)  # 跳过的帧数
        
        try:
            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                
                frame_count += 1
                
                # 处理帧
                processed_frame, data_dict = self.process_frame(
                    frame,
                    enable_blink=True,
                    auto_calibrate=False
                )
                
                # 视频模式下的校准逻辑
                if (
                    data_dict
                    and data_dict.get("raw_angles")
                    and self.head_pose_estimator.initial_pitch is None
                ):
                    pitch, yaw, roll = data_dict["raw_angles"]
                    calibration_frames.append([pitch, yaw, roll])
                    
                    if len(calibration_frames) >= calibration_frame_count:
                        avg_pitch = sum(f[0] for f in calibration_frames) / len(calibration_frames)
                        avg_yaw = sum(f[1] for f in calibration_frames) / len(calibration_frames)
                        avg_roll = sum(f[2] for f in calibration_frames) / len(calibration_frames)
                        
                        self.head_pose_estimator.calibrate(avg_pitch, avg_yaw, avg_roll)
                
                # 记录注意力分数（跳过初始几秒）
                if data_dict and frame_count > skip_frames:
                    attention_score = data_dict.get('attention_score')
                    if attention_score is not None:
                        attention_scores_list.append(float(attention_score))
                
                # 写入输出视频
                out.write(processed_frame)
        
        finally:
            cap.release()
            out.release()
            self.data_logger.close()
        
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
            self._generate_chart_image(attention_scores_list, int(duration), chart_image_path)
        
        # 生成分析数据
        analysis_data = {
            'total_frames': frame_count,
            'processed_frames': len(attention_scores_list),
            'skipped_frames': skip_frames,
            'fps': fps,
            'scores_distribution': {
                'count': len(attention_scores_list),
                'scores': attention_scores_list[:100] if len(attention_scores_list) > 100 else attention_scores_list  # 只保存前100个分数
            },
            'chart_image_path': chart_image_path  # 添加折线图路径
        }
        
        return {
            'avg_focus_score': Decimal(str(round(avg_score, 2))),
            'max_focus_score': Decimal(str(round(max_score, 2))),
            'min_focus_score': Decimal(str(round(min_score, 2))),
            'duration_seconds': int(duration),
            'attention_scores_list': attention_scores_list,
            'analysis_data': analysis_data
        }
    
    def process_realtime_camera_with_window(
        self,
        output_video_path: str,
        camera_index: int = 0,
        skip_initial_seconds: float = 2.0
    ) -> Dict:
        """
        从摄像头实时捕获并处理视频，显示窗口，用户关闭窗口时保存结果
        
        Args:
            output_video_path: 输出视频文件路径
            camera_index: 摄像头索引，默认0
            skip_initial_seconds: 跳过初始几秒的数据（用于剔除初始100分）
        
        Returns:
            dict: 包含处理结果的字典
                - avg_focus_score: 平均专注度分数
                - max_focus_score: 最高专注度分数
                - min_focus_score: 最低专注度分数
                - duration_seconds: 视频时长（秒）
                - attention_scores_list: 所有帧的分数列表
                - analysis_data: 详细分析数据
        """
        import time
        
        # 打开摄像头
        cap = cv.VideoCapture(camera_index)
        
        if not cap.isOpened():
            raise RuntimeError(f"无法打开摄像头 (索引: {camera_index})")
        
        # 获取摄像头属性
        fps = cap.get(cv.CAP_PROP_FPS)
        if fps <= 0:
            fps = 30.0  # 默认30fps
        fps = int(fps)
        width = int(cap.get(cv.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv.CAP_PROP_FRAME_HEIGHT))
        
        # 如果无法获取分辨率，使用默认值
        if width <= 0 or height <= 0:
            width = 640
            height = 480
            cap.set(cv.CAP_PROP_FRAME_WIDTH, width)
            cap.set(cv.CAP_PROP_FRAME_HEIGHT, height)
        
        # 确保输出目录存在
        output_dir = os.path.dirname(output_video_path)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir, exist_ok=True)
        
        # 创建输出视频文件
        fourcc = cv.VideoWriter_fourcc(*'mp4v')
        out = cv.VideoWriter(output_video_path, fourcc, fps, (width, height))
        
        # 重置所有模块
        self.head_pose_estimator = HeadPoseEstimator(moving_average_window=10)
        self.blink_detector = BlinkDetector()
        self.attention_calculator = AttentionScoreCalculator(window_size=30)
        
        frame_count = 0
        calibration_frames = []
        calibration_frame_count = 10
        attention_scores_list = []
        skip_frames = int(skip_initial_seconds * fps)  # 跳过的帧数
        
        # 记录开始时间
        start_time = time.time()
        
        # 窗口名称（使用英文避免编码问题）
        window_name = "Real-time Attention Analysis - Press 'q' or Close Window to Stop"
        chart_window_name = "Attention Score Chart - Real-time"
        
        # 实时折线图数据
        realtime_scores = []
        realtime_times = []
        
        try:
            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                
                frame_count += 1
                
                # 处理帧
                processed_frame, data_dict = self.process_frame(
                    frame,
                    enable_blink=True,
                    auto_calibrate=False
                )
                
                # 视频模式下的校准逻辑
                if (
                    data_dict
                    and data_dict.get("raw_angles")
                    and self.head_pose_estimator.initial_pitch is None
                ):
                    pitch, yaw, roll = data_dict["raw_angles"]
                    calibration_frames.append([pitch, yaw, roll])
                    
                    if len(calibration_frames) >= calibration_frame_count:
                        avg_pitch = sum(f[0] for f in calibration_frames) / len(calibration_frames)
                        avg_yaw = sum(f[1] for f in calibration_frames) / len(calibration_frames)
                        avg_roll = sum(f[2] for f in calibration_frames) / len(calibration_frames)
                        
                        self.head_pose_estimator.calibrate(avg_pitch, avg_yaw, avg_roll)
                
                if data_dict:
                    # 记录注意力分数（跳过初始几秒）
                    current_time = time.time() - start_time
                    if frame_count > skip_frames:
                        attention_score = data_dict.get('attention_score')
                        if attention_score is not None:
                            score_float = float(attention_score)
                            attention_scores_list.append(score_float)
                            # 更新实时折线图数据
                            realtime_scores.append(score_float)
                            realtime_times.append(current_time)
                            # 只保留最近60秒的数据（避免内存过大）
                            if len(realtime_times) > 0 and realtime_times[-1] - realtime_times[0] > 60:
                                realtime_scores.pop(0)
                                realtime_times.pop(0)
                    
                    # 注意：processed_frame 已经包含了美颜和所有可视化内容
                    # process_frame 方法内部已经完成了：
                    # 1. 使用原始帧进行特征分析
                    # 2. 应用美颜到显示帧
                    # 3. 在显示帧上绘制所有可视化内容
                
                # 写入输出视频
                out.write(processed_frame)
                
                # 显示处理后的帧
                cv.imshow(window_name, processed_frame)
                
                # 绘制并显示实时折线图
                if len(realtime_scores) > 0:
                    chart_image = self._draw_realtime_chart(realtime_scores, realtime_times)
                    cv.imshow(chart_window_name, chart_image)
                
                # 检查窗口是否被关闭（按'q'键或关闭窗口）
                key = cv.waitKey(1) & 0xFF
                if key == ord('q'):
                    break
                
                # 检查窗口是否还存在（用户关闭窗口）
                # 如果窗口不存在，getWindowProperty会返回-1
                try:
                    window_prop = cv.getWindowProperty(window_name, cv.WND_PROP_VISIBLE)
                    if window_prop < 1:
                        # 窗口已被关闭
                        break
                except cv.error:
                    # 窗口不存在（已被关闭）
                    break
        
        finally:
            cap.release()
            out.release()
            self.data_logger.close()
            # 关闭所有OpenCV窗口
            try:
                cv.destroyAllWindows()
            except:
                pass
        
        # 计算实际录制时长
        actual_duration = time.time() - start_time
        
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
            self._generate_chart_image(attention_scores_list, int(actual_duration), chart_image_path)
        
        # 生成分析数据
        analysis_data = {
            'total_frames': frame_count,
            'processed_frames': len(attention_scores_list),
            'skipped_frames': skip_frames,
            'fps': fps,
            'scores_distribution': {
                'count': len(attention_scores_list),
                'scores': attention_scores_list[:100] if len(attention_scores_list) > 100 else attention_scores_list  # 只保存前100个分数
            },
            'chart_image_path': chart_image_path  # 添加折线图路径
        }
        
        return {
            'avg_focus_score': Decimal(str(round(avg_score, 2))),
            'max_focus_score': Decimal(str(round(max_score, 2))),
            'min_focus_score': Decimal(str(round(min_score, 2))),
            'duration_seconds': int(actual_duration),
            'attention_scores_list': attention_scores_list,
            'analysis_data': analysis_data
        }
    
    def process_realtime_camera(
        self,
        output_video_path: str,
        duration_seconds: int = 60,
        camera_index: int = 0,
        skip_initial_seconds: float = 2.0
    ) -> Dict:
        """
        从摄像头实时捕获并处理视频
        
        Args:
            output_video_path: 输出视频文件路径
            duration_seconds: 录制时长（秒）
            camera_index: 摄像头索引，默认0
            skip_initial_seconds: 跳过初始几秒的数据（用于剔除初始100分）
        
        Returns:
            dict: 包含处理结果的字典
                - avg_focus_score: 平均专注度分数
                - max_focus_score: 最高专注度分数
                - min_focus_score: 最低专注度分数
                - duration_seconds: 视频时长（秒）
                - attention_scores_list: 所有帧的分数列表
                - analysis_data: 详细分析数据
        """
        import time
        
        # 打开摄像头
        cap = cv.VideoCapture(camera_index)
        
        if not cap.isOpened():
            raise RuntimeError(f"无法打开摄像头 (索引: {camera_index})")
        
        # 获取摄像头属性
        fps = cap.get(cv.CAP_PROP_FPS)
        if fps <= 0:
            fps = 30.0  # 默认30fps
        fps = int(fps)
        width = int(cap.get(cv.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv.CAP_PROP_FRAME_HEIGHT))
        
        # 如果无法获取分辨率，使用默认值
        if width <= 0 or height <= 0:
            width = 640
            height = 480
            cap.set(cv.CAP_PROP_FRAME_WIDTH, width)
            cap.set(cv.CAP_PROP_FRAME_HEIGHT, height)
        
        # 确保输出目录存在
        output_dir = os.path.dirname(output_video_path)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir, exist_ok=True)
        
        # 创建输出视频文件
        fourcc = cv.VideoWriter_fourcc(*'mp4v')
        out = cv.VideoWriter(output_video_path, fourcc, fps, (width, height))
        
        # 重置所有模块
        self.head_pose_estimator = HeadPoseEstimator(moving_average_window=10)
        self.blink_detector = BlinkDetector()
        self.attention_calculator = AttentionScoreCalculator(window_size=30)
        
        frame_count = 0
        calibration_frames = []
        calibration_frame_count = 10
        attention_scores_list = []
        skip_frames = int(skip_initial_seconds * fps)  # 跳过的帧数
        
        # 计算结束时间
        start_time = time.time()
        end_time = start_time + duration_seconds
        
        try:
            while time.time() < end_time:
                ret, frame = cap.read()
                if not ret:
                    break
                
                frame_count += 1
                
                # 处理帧
                processed_frame, data_dict = self.process_frame(
                    frame,
                    enable_blink=True,
                    auto_calibrate=False
                )
                
                # 视频模式下的校准逻辑
                if (
                    data_dict
                    and data_dict.get("raw_angles")
                    and self.head_pose_estimator.initial_pitch is None
                ):
                    pitch, yaw, roll = data_dict["raw_angles"]
                    calibration_frames.append([pitch, yaw, roll])
                    
                    if len(calibration_frames) >= calibration_frame_count:
                        avg_pitch = sum(f[0] for f in calibration_frames) / len(calibration_frames)
                        avg_yaw = sum(f[1] for f in calibration_frames) / len(calibration_frames)
                        avg_roll = sum(f[2] for f in calibration_frames) / len(calibration_frames)
                        
                        self.head_pose_estimator.calibrate(avg_pitch, avg_yaw, avg_roll)
                
                # 记录注意力分数（跳过初始几秒）
                if data_dict and frame_count > skip_frames:
                    attention_score = data_dict.get('attention_score')
                    if attention_score is not None:
                        attention_scores_list.append(float(attention_score))
                
                # 写入输出视频
                out.write(processed_frame)
        
        finally:
            cap.release()
            out.release()
            self.data_logger.close()
        
        # 计算实际录制时长
        actual_duration = time.time() - start_time
        
        # 计算统计信息
        if attention_scores_list:
            avg_score = float(np.mean(attention_scores_list))
            max_score = float(np.max(attention_scores_list))
            min_score = float(np.min(attention_scores_list))
        else:
            avg_score = 0.0
            max_score = 0.0
            min_score = 0.0
        
        # 生成分析数据
        analysis_data = {
            'total_frames': frame_count,
            'processed_frames': len(attention_scores_list),
            'skipped_frames': skip_frames,
            'fps': fps,
            'scores_distribution': {
                'count': len(attention_scores_list),
                'scores': attention_scores_list[:100] if len(attention_scores_list) > 100 else attention_scores_list  # 只保存前100个分数
            }
        }
        
        return {
            'avg_focus_score': Decimal(str(round(avg_score, 2))),
            'max_focus_score': Decimal(str(round(max_score, 2))),
            'min_focus_score': Decimal(str(round(min_score, 2))),
            'duration_seconds': int(actual_duration),
            'attention_scores_list': attention_scores_list,
            'analysis_data': analysis_data
        }
    
    def process_realtime_video(
        self,
        video_data: str,
        output_video_path: str,
        duration_seconds: Optional[int] = None,
        skip_initial_seconds: float = 2.0
    ) -> Dict:
        """
        处理实时视频流（已废弃，保留用于兼容性）
        
        Args:
            video_data: base64编码的视频数据或视频文件路径
            output_video_path: 输出视频文件路径
            duration_seconds: 视频时长（秒），如果提供则使用，否则从视频中获取
            skip_initial_seconds: 跳过初始几秒的数据（用于剔除初始100分）
        
        Returns:
            dict: 包含处理结果的字典
        """
        import base64
        import tempfile
        
        # 判断是base64还是文件路径
        if os.path.exists(video_data):
            # 是文件路径
            input_video_path = video_data
        else:
            # 是base64编码
            try:
                # 解码base64
                video_bytes = base64.b64decode(video_data)
                # 创建临时文件
                with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as tmp_file:
                    tmp_file.write(video_bytes)
                    input_video_path = tmp_file.name
            except Exception as e:
                raise ValueError(f"无法解码视频数据: {str(e)}")
        
        try:
            # 使用process_video处理
            result = self.process_video(input_video_path, output_video_path, skip_initial_seconds)
            
            # 如果提供了duration_seconds，使用它
            if duration_seconds:
                result['duration_seconds'] = duration_seconds
            
            return result
        finally:
            # 如果是临时文件，删除它
            if not os.path.exists(video_data) and os.path.exists(input_video_path):
                try:
                    os.unlink(input_video_path)
                except:
                    pass

