"""
下载 MediaPipe Face Landmarker 模型文件
用于支持 mediapipe 0.10+ 版本的 API
"""
import os
import urllib.request
import sys

def download_model():
    """下载 MediaPipe 模型文件"""
    # 模型下载地址
    model_url = 'https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task'
    
    # 保存路径：Real-time Attention 目录
    script_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    model_dir = os.path.join(script_dir, 'Real-time Attention')
    model_path = os.path.join(model_dir, 'face_landmarker.task')
    
    # 如果文件已存在，询问是否覆盖
    if os.path.exists(model_path):
        response = input(f"模型文件已存在: {model_path}\n是否覆盖? (y/n): ")
        if response.lower() != 'y':
            print("取消下载。")
            return
    
    print(f"正在下载 MediaPipe 模型文件...")
    print(f"下载地址: {model_url}")
    print(f"保存路径: {model_path}")
    
    try:
        # 创建目录（如果不存在）
        os.makedirs(model_dir, exist_ok=True)
        
        # 下载文件
        def show_progress(block_num, block_size, total_size):
            downloaded = block_num * block_size
            percent = min(downloaded * 100 / total_size, 100)
            sys.stdout.write(f"\r下载进度: {percent:.1f}% ({downloaded}/{total_size} bytes)")
            sys.stdout.flush()
        
        urllib.request.urlretrieve(model_url, model_path, show_progress)
        print(f"\n模型文件下载成功！")
        print(f"文件位置: {model_path}")
        print(f"文件大小: {os.path.getsize(model_path) / (1024*1024):.2f} MB")
    except Exception as e:
        print(f"\n下载失败: {str(e)}")
        print("\n请手动下载模型文件：")
        print(f"  1. 访问: {model_url}")
        print(f"  2. 保存到: {model_path}")
        sys.exit(1)

if __name__ == '__main__':
    download_model()







