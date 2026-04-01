"""DashScope TTS 客户端 - 使用 DashScope speech synthesis API"""

import os

# 禁用系统代理
for key in list(os.environ.keys()):
    if 'proxy' in key.lower():
        os.environ.pop(key, None)

import base64
import hashlib
import hmac
import time
import uuid
from typing import Literal

from src.utils.http_client import create_http_client


class DashScopeTTS:
    """DashScope TTS 客户端

    支持的语音模型和声音:
    - 通用模型: cosmic (默认), aurora, star, breeze, ocean, forest, flute, Xuanxuan, Xiaobing, Xianxin
    - 专业模型: 多个音色选项
    """

    BASE_URL = "https://dashscope.aliyuncs.com/api/v1/services/aigc/speech/generation"

    # 语音名称映射
    VOICE_MAP = {
        # 通用音色
        "female-yunxi": "female-yunxi",
        "male-yunyang": "male-yunyang",
        "female-yunxia": "female-yunxia",
        "male-yunyang_v2": "male-yunyang_v2",
        # 活泼风格
        "male-shaoming": "male-shaoming",
        "female-shaolihui": "female-shaolihui",
        # 温柔风格
        "female-zhiqian": "female-zhiqian",
        "male-zhiqian_v2": "male-zhiqian_v2",
    }

    def __init__(
        self,
        api_key: str,
        voice: str = "female-yunxi",
        model: str = "cosyvoice-v1",
    ):
        """初始化 DashScope TTS 客户端

        Args:
            api_key: DashScope API 密钥
            voice: 声音名称，默认为 female-yunxi
            model: 语音合成模型，默认为 cosyvoice-v1
        """
        self.api_key = api_key
        self.voice = voice
        self.model = model
        self.client = create_http_client(timeout=120.0, max_retries=3)

    def _generate_auth_header(self) -> dict:
        """生成 DashScope API 认证 header

        DashScope 使用 HMAC-SHA256 签名进行认证
        """
        # API Key 格式: "sk-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
        # 需要使用 API Key 的 secret 部分进行签名
        key_parts = self.api_key.split("-")
        if len(key_parts) >= 3:
            secret = "-".join(key_parts[2:])  # sk- 后面的部分
        else:
            secret = self.api_key

        # 生成签名
        timestamp = str(int(time.time()))
        nonce = str(uuid.uuid4())

        # 签名内容
        sign_content = f"ALYAccessKeyId={self.api_key}&Timestamp={timestamp}&Nonce={nonce}"

        # 使用 HMAC-SHA256
        signature = hmac.new(
            secret.encode("utf-8"),
            sign_content.encode("utf-8"),
            hashlib.sha256
        ).base64()

        auth_header = f"ALYAccessKeyId={self.api_key},Timestamp={timestamp},Nonce={nonce},Signature={signature}"

        return {
            "Authorization": auth_header,
            "Content-Type": "application/json",
            "X-DashScope-DataInspection": "disable",
        }

    def synthesize(
        self,
        text: str,
        voice: str | None = None,
        output_path: str = "output.mp3",
        speed_ratio: float = 1.0,
        pitch_ratio: float = 1.0,
        volume_ratio: float = 1.0,
    ) -> str:
        """将文本转为语音，返回输出文件路径

        Args:
            text: 要转换的文本（建议在2000字以内）
            voice: 声音名称，如果为None则使用初始化时设置的声音
            output_path: 输出文件路径
            speed_ratio: 语速比例，默认为1.0
            pitch_ratio: 音调比例，默认为1.0
            volume_ratio: 音量比例，默认为1.0

        Returns:
            输出文件路径
        """
        voice = voice or self.voice

        # 构建请求
        url = self.BASE_URL

        headers = self._generate_auth_header()

        payload = {
            "model": self.model,
            "input": {
                "text": text,
            },
            "parameters": {
                "voice": voice,
                "speed_ratio": speed_ratio,
                "pitch_ratio": pitch_ratio,
                "volume_ratio": volume_ratio,
                "format": "mp3",
                "sample_rate": 32000,
            },
        }

        response = self.client.post(
            url,
            headers=headers,
            json=payload,
            timeout=120,
        )

        if response.status_code == 200:
            # 成功响应
            data = response.json()

            # 检查业务错误
            if data.get("code"):
                raise RuntimeError(f"DashScope API 错误: {data.get('message', data)}")

            # 获取音频数据 (base64 编码)
            output_data = data.get("data", {})
            audio_content = output_data.get("audio", {}).get("audio_data")

            if not audio_content:
                raise RuntimeError(f"DashScope API 返回异常: 缺少音频数据")

            # 解码并写入文件
            audio_bytes = base64.b64decode(audio_content)
            with open(output_path, "wb") as f:
                f.write(audio_bytes)

            return output_path

        elif response.status_code == 400:
            error_data = response.json()
            raise RuntimeError(f"DashScope API 请求错误: {error_data.get('message', error_data)}")

        elif response.status_code == 401:
            raise RuntimeError("DashScope API 认证失败，请检查 API 密钥")

        elif response.status_code == 429:
            raise RuntimeError("DashScope API 请求频率超限，请稍后重试")

        else:
            raise RuntimeError(f"DashScope API 错误 (HTTP {response.status_code}): {response.text}")

    def synthesize_streaming(
        self,
        text: str,
        voice: str | None = None,
        speed_ratio: float = 1.0,
        pitch_ratio: float = 1.0,
    ) -> bytes:
        """将文本转为语音，返回音频数据（用于流式播放）

        Args:
            text: 要转换的文本
            voice: 声音名称
            speed_ratio: 语速比例
            pitch_ratio: 音调比例

        Returns:
            MP3 格式的音频数据 (bytes)
        """
        voice = voice or self.voice

        url = self.BASE_URL
        headers = self._generate_auth_header()

        payload = {
            "model": self.model,
            "input": {
                "text": text,
            },
            "parameters": {
                "voice": voice,
                "speed_ratio": speed_ratio,
                "pitch_ratio": pitch_ratio,
                "volume_ratio": 1.0,
                "format": "mp3",
                "sample_rate": 32000,
            },
        }

        response = self.client.post(
            url,
            headers=headers,
            json=payload,
            timeout=120,
        )

        if response.status_code == 200:
            data = response.json()
            if data.get("code"):
                raise RuntimeError(f"DashScope API 错误: {data.get('message', data)}")

            output_data = data.get("data", {})
            audio_content = output_data.get("audio", {}).get("audio_data")

            if not audio_content:
                raise RuntimeError(f"DashScope API 返回异常: 缺少音频数据")

            return base64.b64decode(audio_content)

        else:
            raise RuntimeError(f"DashScope API 错误 (HTTP {response.status_code}): {response.text}")
