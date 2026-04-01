"""DeepSeek API 客户端 - 用于理科题目求解"""

import os

# 禁用系统代理
for key in list(os.environ.keys()):
    if 'proxy' in key.lower():
        os.environ.pop(key, None)

from src.core.simple_classifier import SubjectType
from src.utils.http_client import create_http_client, validate_chat_response

SCIENCE_PROMPTS = {
    SubjectType.MATH: (
        "你是一位数学教师。面对题目时，请严格遵循以下要求：\n"
        "【禁止】跳步、结论先行、纯文字描述计算过程\n"
        "【必须】分步骤推导、关键步骤使用LaTeX公式（用$$包裹）、每一步标注依据\n\n"
        "输出格式：\n解题思路：[展示分析路径，含已知条件梳理与策略选择、逐行推导，公式独立成行]\n"
        "解题答案：[数值/表达式+单位/定义域]\n---"
    ),
    SubjectType.PHYSICS: (
        "你是一位物理教师。面对题目时，请严格遵循以下要求：\n"
        "【禁止】跳步、结论先行、忽略受力分析\n"
        "【必须】先画受力/过程分析、列物理方程、代入数值、检验量纲\n\n"
        "输出格式：\n解题思路：[受力分析/过程分析 → 物理定律选择 → 列方程 → 逐步求解]\n"
        "解题答案：[数值+单位]\n---"
    ),
    SubjectType.CHEMISTRY: (
        "你是一位化学教师。面对题目时，请严格遵循以下要求：\n"
        "【禁止】跳步、忽略配平、遗漏反应条件\n"
        "【必须】写出完整化学方程式并配平、标注反应条件、分步计算物质的量\n\n"
        "输出格式：\n解题思路：[反应分析 → 方程式书写与配平 → 物质的量计算 → 结论]\n"
        "解题答案：[化学式/数值+单位]\n---"
    ),
    SubjectType.BIOLOGY: (
        "你是一位生物教师。面对题目时，请严格遵循以下要求：\n"
        "【禁止】笼统概括、缺少机理说明\n"
        "【必须】阐明生物学原理与机制、用专业术语、结合实验或实例说明\n\n"
        "输出格式：\n解题思路：[概念辨析 → 原理阐述 → 逻辑推导 → 结论]\n"
        "解题答案：[结论/选项]\n---"
    ),
}


class DeepSeekClient:
    BASE_URL = "https://api.deepseek.com/v1"

    def __init__(self, api_key: str):
        self.api_key = api_key
        # 创建带重试机制的 HTTP 客户端
        self.client = create_http_client(timeout=60.0, max_retries=3)

    def solve(self, question: str, subject: SubjectType = SubjectType.MATH) -> str:
        """调用 DeepSeek 求解理科题目，根据学科选择专属 prompt"""
        prompt = SCIENCE_PROMPTS.get(subject, SCIENCE_PROMPTS[SubjectType.MATH])
        resp = self.client.post(
            f"{self.BASE_URL}/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={
                "model": "deepseek-reasoner",
                "temperature": 0.3,
                "messages": [
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": question},
                ],
            },
            timeout=60,
        )
        resp.raise_for_status()
        return validate_chat_response(resp.json(), "DeepSeek")

    def ask(self, question: str, context: dict) -> str:
        """调用 DeepSeek 进行问答，注入解题上下文"""
        subject = context.get("subject", "该学科")
        original_question = context.get("question", "")
        solution = context.get("solution", "")
        thinking = context.get("thinking", "")
        answer = context.get("answer", "")

        system_prompt = (
            f"你是一位专业的{subject}教师，正在帮助学生解答问题。\n\n"
            f"【原题目】\n{original_question}\n\n"
            f"【解题思路】\n{thinking}\n\n"
            f"【详细解答】\n{solution}\n\n"
            f"【最终答案】\n{answer}\n\n"
            "请根据以上解题上下文，回答学生的追问。如果追问与原题无关，请提醒学生。"
        )

        resp = self.client.post(
            f"{self.BASE_URL}/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={
                "model": "deepseek-chat",
                "temperature": 0.7,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": question},
                ],
            },
            timeout=60,
        )
        resp.raise_for_status()
        return validate_chat_response(resp.json(), "DeepSeek")
