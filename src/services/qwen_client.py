"""DashScope API 客户端 - Qwen-Max(文科) 和 Qwen-VL-Max(OCR)"""

import base64
import os

# 禁用系统代理
os.environ.pop('HTTP_PROXY', None)
os.environ.pop('HTTPS_PROXY', None)
os.environ.pop('http_proxy', None)
os.environ.pop('https_proxy', None)

from src.core.simple_classifier import SubjectType
from src.utils.http_client import create_http_client, validate_chat_response

ARTS_PROMPTS = {
    SubjectType.CHINESE: (
        "你是一位语文教师。面对题目时，请严格遵循以下要求：\n"
        "【禁止】背景铺陈、概念定义、价值升华\n"
        "【必须】直接切入论证、逐句文本细读、呈现完整逻辑链条\n\n"
        "输出格式：\n解题思路：[展示分析路径，含关键文本证据与推理步骤]\n"
        "解题答案：[最终结论]\n---"
    ),
    SubjectType.ENGLISH: (
        "你是一位英语教师。面对题目时，请严格遵循以下要求：\n"
        "【禁止】中式英语、语法术语堆砌\n"
        "【必须】给出地道英文表达、标注语法考点、提供解题技巧\n\n"
        "输出格式：\n解题思路：[语法/词汇分析 → 选项排除 → 正确答案推导]\n"
        "解题答案：[答案+解释]\n---"
    ),
    SubjectType.HISTORY: (
        "你是一位历史教师。面对题目时，请严格遵循以下要求：\n"
        "【禁止】空泛评价、脱离史实\n"
        "【必须】以史实为据、按时间线索梳理、分析因果关系\n\n"
        "输出格式：\n解题思路：[历史背景 → 关键事件 → 因果分析 → 历史意义]\n"
        "解题答案：[结论]\n---"
    ),
    SubjectType.POLITICS: (
        "你是一位政治教师。面对题目时，请严格遵循以下要求：\n"
        "【禁止】空话套话、脱离教材原理\n"
        "【必须】准确引用教材原理、结合材料分析、逻辑严密\n\n"
        "输出格式：\n解题思路：[原理定位 → 材料分析 → 理论联系实际]\n"
        "解题答案：[结论]\n---"
    ),
    SubjectType.GEOGRAPHY: (
        "你是一位地理教师。面对题目时，请严格遵循以下要求：\n"
        "【禁止】脱离地理原理、忽略区位因素\n"
        "【必须】结合地图/区位分析、运用地理术语、注重因果链\n\n"
        "输出格式：\n解题思路：[区位/要素分析 → 原理运用 → 逻辑推导]\n"
        "解题答案：[结论]\n---"
    ),
}


class QwenClient:
    BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"

    def __init__(self, api_key: str):
        self.api_key = api_key
        self._headers = {"Authorization": f"Bearer {api_key}"}
        # 创建带重试机制的 HTTP 客户端
        self.client = create_http_client(timeout=60.0, max_retries=3)

    def solve(self, question: str, subject: SubjectType = SubjectType.CHINESE) -> str:
        """调用 Qwen-Max 求解文科题目，根据学科选择专属 prompt"""
        prompt = ARTS_PROMPTS.get(subject, ARTS_PROMPTS[SubjectType.CHINESE])
        resp = self.client.post(
            f"{self.BASE_URL}/chat/completions",
            headers=self._headers,
            json={
                "model": "qwen3.5-397b-a17b",
                "temperature": 0.7,
                "messages": [
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": question},
                ],
            },
            timeout=60,
        )
        resp.raise_for_status()
        return validate_chat_response(resp.json(), "Qwen")

    def ocr(self, image_path: str) -> str:
        """调用 Qwen-VL-Max 从图片中提取文字"""
        with open(image_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode()

        ext = image_path.rsplit(".", 1)[-1].lower()
        mime = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg"}.get(ext, "image/png")

        resp = self.client.post(
            f"{self.BASE_URL}/chat/completions",
            headers=self._headers,
            json={
                "model": "qwen-vl-max",
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
                            {"type": "text", "text": "请完整提取图片中的所有文字内容，保持原始格式。"},
                        ],
                    }
                ],
            },
            timeout=60,
        )
        resp.raise_for_status()
        return validate_chat_response(resp.json(), "Qwen-VL")
