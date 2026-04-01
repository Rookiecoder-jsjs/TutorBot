"""模型路由器 - 根据学科类型分发到不同模型"""

from src.core.simple_classifier import SubjectType, SubjectCategory, get_category
from src.services.deepseek_client import DeepSeekClient
from src.services.qwen_client import QwenClient


class ModelRouter:
    def __init__(self, deepseek: DeepSeekClient, qwen: QwenClient):
        self.deepseek = deepseek
        self.qwen = qwen

    def solve(self, question: str, subject: SubjectType) -> str:
        """根据学科大类路由到对应模型求解"""
        if get_category(subject) == SubjectCategory.SCIENCE:
            return self.deepseek.solve(question, subject)
        else:
            return self.qwen.solve(question, subject)
