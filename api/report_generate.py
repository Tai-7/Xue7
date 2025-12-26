import requests
import json
import os
import time
from typing import Optional, Dict

# ======================
# 配置
# ======================

DIFY_API_KEY = "app-2FVngli5KvsYcQAdMu20Exzh"
BASE_URL = "https://api.dify.ai/v1"
CSV_WORKFLOW_VARIABLE_NAME = "input_file"

# ======================
# Step 1：上传 CSV
# ======================

def upload_csv_file(file_path: str, user: str) -> str:
    """
    上传 CSV 文件到 Dify，返回 upload_file_id
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"CSV 文件不存在: {file_path}")

    url = f"{BASE_URL}/files/upload"
    headers = {
        "Authorization": f"Bearer {DIFY_API_KEY}",
    }

    print(f"📤 上传CSV文件到Dify: {file_path}")
    file_size = os.path.getsize(file_path)
    print(f"📏 文件大小: {file_size} 字节")

    with open(file_path, "rb") as f:
        files = {
            # CSV 必须当作 document
            "file": (os.path.basename(file_path), f, "text/csv")
        }
        data = {
            "user": user,
        }

        resp = requests.post(url, headers=headers, files=files, data=data)

    print(f"📡 上传响应状态码: {resp.status_code}")

    if resp.status_code != 201:
        error_text = resp.text
        print(f"❌ CSV上传失败: {resp.status_code}\n{error_text}")
        raise RuntimeError(
            f"CSV 上传失败: {resp.status_code}\n{error_text}"
        )

    file_id = resp.json()["id"]
    print(f"✅ CSV上传成功，file_id: {file_id}")
    return file_id


# ======================
# Step 2：执行 Workflow（Blocking）
# ======================

def run_workflow_blocking(
    file_id: str,
    user: str
) -> Dict:
    """
    blocking 模式执行 workflow，返回完整 JSON 结果
    """
    url = f"{BASE_URL}/workflows/run"
    headers = {
        "Authorization": f"Bearer {DIFY_API_KEY}",
        "Content-Type": "application/json",
    }

    payload = {
        "inputs": {
            CSV_WORKFLOW_VARIABLE_NAME: [
                {
                    "transfer_method": "local_file",
                    "upload_file_id": file_id,
                    "type": "document"
                }
            ]
        },
        "response_mode": "blocking",
        "user": user
    }

    resp = requests.post(url, headers=headers, json=payload)

    if resp.status_code != 200:
        raise RuntimeError(
            f" Workflow 执行失败: {resp.status_code}\n{resp.text}"
        )

    return resp.json()


# ======================
# Step 3：执行 Workflow（Streaming）
# ======================

def run_workflow_streaming(
    file_id: str,
    user: str
) -> str:
    """
    streaming 模式执行 workflow，实时打印并收集文本
    """
    url = f"{BASE_URL}/workflows/run"
    headers = {
        "Authorization": f"Bearer {DIFY_API_KEY}",
        "Content-Type": "application/json",
    }

    payload = {
        "inputs": {
            CSV_WORKFLOW_VARIABLE_NAME: [
                {
                    "transfer_method": "local_file",
                    "upload_file_id": file_id,
                    "type": "document"
                }
            ]
        },
        "response_mode": "streaming",
        "user": user
    }

    # collected_text = []
    # print(f"🔗 调用Dify API: {url}")
    # print(f"📦 请求payload: {json.dumps(payload, indent=2, ensure_ascii=False)}")
    #
    # with requests.post(
    #     url, headers=headers, json=payload, stream=True, timeout=300
    # ) as resp:
    #
    #     print(f"📡 HTTP状态码: {resp.status_code}")
    #
    #     if resp.status_code != 200:
    #         error_text = resp.text
    #         print(f"❌ Workflow执行失败: {resp.status_code}\n{error_text}")
    #         raise RuntimeError(
    #             f"Workflow 执行失败: {resp.status_code}\n{error_text}"
    #         )
    #
    #     event_count = 0
    #     workflow_outputs = {}  # 存储workflow的输出
    #
    #     for line in resp.iter_lines(decode_unicode=True):
    #         if not line:
    #             continue
    #
    #         if not line.startswith("data:"):
    #             print(f"⚠️  收到非data行: {line[:100]}")
    #             continue
    #
    #         raw = line[len("data:"):].strip()
    #         if not raw:
    #             continue
    #
    #         try:
    #             event = json.loads(raw)
    #             event_type = event.get("event")
    #             event_count += 1
    #
    #             print(f"📨 收到事件 #{event_count}: type={event_type}")
    #
    #             # 打印完整事件内容（用于调试）
    #             if event_count <= 3:  # 只打印前3个事件的完整内容
    #                 print(f"📋 事件完整内容: {json.dumps(event, indent=2, ensure_ascii=False)[:500]}")
    #
    #             if event_type == "text_chunk":
    #                 text = event.get("data", {}).get("text", "")
    #                 if text:
    #                     print(f"📝 文本块: {text[:100]}...")
    #                     collected_text.append(text)
    #             elif event_type == "workflow_finished":
    #                 print(f"✅ Workflow完成")
    #                 # 检查是否有输出数据
    #                 data = event.get("data", {})
    #                 print(f"📋 workflow_finished事件完整数据: {json.dumps(data, indent=2, ensure_ascii=False)[:800]}")
    #                 if "outputs" in data:
    #                     workflow_outputs = data["outputs"]
    #                     print(f"📦 Workflow输出: {json.dumps(workflow_outputs, indent=2, ensure_ascii=False)[:500]}")
    #                 else:
    #                     print(f"⚠️  workflow_finished事件中没有outputs字段")
    #             elif event_type == "node_finished":
    #                 # 节点完成时可能包含输出
    #                 data = event.get("data", {})
    #                 node_id = data.get("node_id", "")
    #                 outputs = data.get("outputs", {})
    #                 if outputs:
    #                     print(f"📦 节点 {node_id} 输出: {json.dumps(outputs, indent=2, ensure_ascii=False)[:300]}")
    #                     # 尝试从节点输出中提取文本
    #                     for key, value in outputs.items():
    #                         if isinstance(value, str) and value.strip():
    #                             print(f"📝 从节点输出提取文本 ({key}): {value[:100]}...")
    #                             collected_text.append(value)
    #             elif event_type == "workflow_started":
    #                 print(f"🚀 Workflow开始")
    #             elif event_type == "error":
    #                 error_msg = event.get("data", {}).get("message", "未知错误")
    #                 print(f"❌ Workflow错误: {error_msg}")
    #             else:
    #                 # 打印其他事件的data部分，可能包含有用信息
    #                 data = event.get("data", {})
    #                 if data:
    #                     print(f"ℹ️  事件数据: {json.dumps(data, indent=2, ensure_ascii=False)[:300]}")
    #         except json.JSONDecodeError as e:
    #             print(f"⚠️  JSON解析失败: {raw[:100]}, 错误: {str(e)}")
    #             continue
    #
    # result = "".join(collected_text)
    # print(f"📊 总共收集到 {len(collected_text)} 个文本块，总长度: {len(result)}")
    #
    # # 如果没有收集到文本，尝试从workflow_outputs中提取
    # if not result and workflow_outputs:
    #     print(f"⚠️  未收集到文本块，尝试从workflow输出中提取...")
    #     # 尝试将所有输出转换为字符串
    #     for key, value in workflow_outputs.items():
    #         if isinstance(value, str) and value.strip():
    #             result = value
    #             print(f"✅ 从workflow输出提取文本 ({key}): {value[:100]}...")
    #             break
    #         elif isinstance(value, (dict, list)):
    #             # 如果是字典或列表，转换为JSON字符串
    #             result = json.dumps(value, ensure_ascii=False, indent=2)
    #             print(f"✅ 从workflow输出提取JSON ({key})")
    #             break
    #
    # # 如果还是没有结果，返回workflow_outputs的JSON表示
    # if not result and workflow_outputs:
    #     result = json.dumps(workflow_outputs, ensure_ascii=False, indent=2)
    #     print(f"✅ 返回workflow输出的JSON表示")
    #
    # return result

    try:
        response = requests.post(url, headers=headers, json=payload, stream=True)
        response.raise_for_status()

        full_analysis_text = ""

        # 核心修改：正确处理流式响应
        for line in response.iter_lines():
            if line:
                decoded_line = line.decode('utf-8')
                # Dify 返回的数据格式是 "data: {...}"
                if decoded_line.startswith('data: '):
                    json_str = decoded_line[6:]  # 去掉 "data: " 前缀
                    try:
                        data = json.loads(json_str)
                        event_type = data.get('event')

                        # === 关键：只处理包含文本的事件，过滤掉 ID ===

                        # 1. 普通对话/工作流输出
                        if event_type == 'message' or event_type == 'text_chunk':
                            answer = data.get('answer', '') or data.get('text', '')
                            full_analysis_text += answer
                            # print(answer, end="", flush=True) # 可选：实时打印

                        # 2. 工作流结束 (Workflow API 可能会在这里返回最终 outputs)
                        elif event_type == 'workflow_finished':
                            outputs = data.get('data', {}).get('outputs', {})
                            # 如果之前的事件没返回文本，可能全在这里
                            if not full_analysis_text and outputs:
                                # 假设输出字段叫 'result' 或 'text'，根据您的编排调整
                                full_analysis_text = outputs.get('result', '') or outputs.get('text', '') or str(
                                    outputs)

                        # 3. 错误处理
                        elif event_type == 'error':
                            print(f"Dify Error: {data}")

                        # 4. 忽略其他事件 (workflow_started, node_started 等)
                        # 这些事件只包含 UUID，绝对不要拼接到 full_analysis_text 中！
                        else:
                            pass

                    except json.JSONDecodeError:
                        pass

        return json.full_analysis_text

    except Exception as e:
        print(f"API调用失败: {e}")
        return "分析生成失败"


# ======================
# Step 4：统一封装接口
# ======================

def report_generate(
    csv_file_path: str,
    user: str = "report-user",
    response_mode: str = "streaming",
    save_path: Optional[str] = None
) -> Optional[str]:
    """
    统一对外接口：CSV → Dify Workflow → 分析报告

    Args:
        csv_file_path: CSV 文件路径
        user: 用户标识
        response_mode: "blocking" | "streaming"
        save_path: 可选，保存输出文本到文件

    Returns:
        streaming 模式返回完整文本
        blocking 模式返回 None（结果在控制台 / JSON 中）
    """

    start_time = time.time()
    print(f"🚀 开始生成报告，CSV路径: {csv_file_path}, 用户: {user}, 模式: {response_mode}")

    # 1️上传 CSV
    file_id = upload_csv_file(csv_file_path, user)

    # 2️执行 Workflow
    if response_mode == "blocking":
        result = run_workflow_blocking(file_id, user)
        outputs = result["data"].get("outputs", {})
        text = json.dumps(outputs, ensure_ascii=False, indent=2)
        print(text)

    elif response_mode == "streaming":
        text = run_workflow_streaming(file_id, user)
        print(f"⏱️  总耗时: {time.time() - start_time:.2f}秒")

    else:
        raise ValueError("response_mode 必须是 'blocking' 或 'streaming'")

    if save_path:
        with open(save_path, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"💾 结果已保存到: {save_path}")

    return text


# ======================
# 本地测试入口
# ======================

# if __name__ == "__main__":
#     CSV_FILE_PATH = "logs/eye_tracking_log_2025-12-25_12-36-50.csv"
#
#     report_generate(
#         csv_file_path=CSV_FILE_PATH,
#         user="csv-analysis-user",
#         response_mode="streaming",   # 或 "blocking"
#     )
