"""Minimax TTS 客户端 - speech-02-hd"""

import os

# 禁用系统代理
for key in list(os.environ.keys()):
    if 'proxy' in key.lower():
        os.environ.pop(key, None)

from src.utils.http_client import create_http_client


class MinimaxTTS:
    BASE_URL = "https://api.minimax.chat/v1/t2a_v2"

    def __init__(self, api_key: str, group_id: str):
        self.api_key = api_key
        self.group_id = group_id
        # 创建带重试机制的 HTTP 客户端
        self.client = create_http_client(timeout=120.0, max_retries=3)

    def synthesize(self, text: str, voice: str = "male-qn-qingse", output_path: str = "output.mp3") -> str:
        """将文本转为语音，返回输出文件路径"""
        resp = self.client.post(
            f"{self.BASE_URL}?GroupId={self.group_id}",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": "speech-2.6-turbo",
                "text": text,
                "voice_setting": {
                    "voice_id": voice,
                    "speed": 1.0,
                    "vol": 1.0,
                    "pitch": 0,
                },
                "audio_setting": {
                    "sample_rate": 32000,
                    "format": "mp3",
                },
            },
            timeout=120,
        )
        resp.raise_for_status()
        data = resp.json()

        # 检查 API 错误
        base_resp = data.get("base_resp", {})
        if base_resp.get("status_code", 0) != 0:
            raise RuntimeError(f"Minimax API 错误: {base_resp.get('status_msg', data)}")
        if "data" not in data or "audio" not in data.get("data", {}):
            raise RuntimeError(f"Minimax API 返回异常: {data}")

        # 解码音频数据（hex 编码）并写入文件
        audio_hex = data["data"]["audio"]
        with open(output_path, "wb") as f:
            f.write(bytes.fromhex(audio_hex))

        return output_path
