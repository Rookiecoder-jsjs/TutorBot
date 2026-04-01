"""HTTP 客户端工具模块 - 提供连接池复用和重试机制"""

import httpx
import time
import logging
from typing import Optional

logger = logging.getLogger(__name__)

# 配置连接限制
_limits = httpx.Limits(
    max_keepalive_connections=10,
    max_connections=20,
    keepalive_expiry=30.0,
)

# 需要重试的异常类型
RETRY_EXCEPTIONS = (
    httpx.ReadTimeout,
    httpx.ConnectTimeout,
    httpx.PoolTimeout,
    httpx.ConnectError,
)


class APIResponseError(Exception):
    """API 响应结构错误"""
    pass


def validate_chat_response(response: dict, source: str = "unknown") -> str:
    """校验聊天 API 响应结构并返回内容

    Args:
        response: API 响应字典
        source: API 来源标识（用于错误信息）

    Returns:
        消息内容字符串

    Raises:
        APIResponseError: 响应结构不符合预期时
    """
    try:
        choices = response.get("choices")
        if not choices:
            raise APIResponseError(f"{source}: 响应缺少 choices 字段: {response}")

        if not isinstance(choices, list) or len(choices) == 0:
            raise APIResponseError(f"{source}: choices 为空或格式错误: {response}")

        first_choice = choices[0]
        if not isinstance(first_choice, dict):
            raise APIResponseError(f"{source}: choice[0] 格式错误: {first_choice}")

        message = first_choice.get("message")
        if not isinstance(message, dict):
            raise APIResponseError(f"{source}: message 格式错误: {message}")

        content = message.get("content")
        if content is None:
            raise APIResponseError(f"{source}: content 为空")

        return content

    except (KeyError, IndexError, TypeError) as e:
        raise APIResponseError(f"{source}: 响应解析失败 {type(e).__name__}: {response}") from e


class RetryClient:
    """包装 httpx.Client，添加超时重试逻辑"""

    def __init__(
        self,
        proxy: Optional[str] = None,
        timeout: float = 60.0,
        max_retries: int = 3,
        retry_delay: float = 1.0,
    ):
        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        # 创建基础传输层
        transport = httpx.HTTPTransport(
            proxy=proxy,
        )
        self._client = httpx.Client(
            transport=transport,
            limits=_limits,
            timeout=httpx.Timeout(timeout),
        )

    def post(self, url: str, **kwargs) -> httpx.Response:
        """发送 POST 请求，自动重试超时错误"""
        last_exception = None

        for attempt in range(self.max_retries + 1):
            try:
                response = self._client.post(url, **kwargs)
                # 对于 429/500-504 状态码也进行重试
                if response.status_code in (429, 500, 502, 503, 504):
                    if attempt < self.max_retries:
                        wait_time = self.retry_delay * (2 ** attempt)  # 指数退避
                        logger.warning(
                            f"请求失败 (状态码 {response.status_code})，"
                            f"{attempt + 1}/{self.max_retries} 次重试，"
                            f"等待 {wait_time:.1f}s"
                        )
                        time.sleep(wait_time)
                        continue
                return response
            except RETRY_EXCEPTIONS as e:
                last_exception = e
                if attempt < self.max_retries:
                    wait_time = self.retry_delay * (2 ** attempt)  # 指数退避
                    logger.warning(
                        f"{type(e).__name__} (attempt {attempt + 1}/{self.max_retries}), "
                        f"retrying in {wait_time:.1f}s..."
                    )
                    time.sleep(wait_time)
                else:
                    logger.error(f"达到最大重试次数 ({self.max_retries})，放弃请求")

        # 所有重试都失败后，抛出最后一次异常
        raise last_exception

    def get(self, url: str, **kwargs) -> httpx.Response:
        """发送 GET 请求，自动重试超时错误"""
        last_exception = None

        for attempt in range(self.max_retries + 1):
            try:
                return self._client.get(url, **kwargs)
            except RETRY_EXCEPTIONS as e:
                last_exception = e
                if attempt < self.max_retries:
                    wait_time = self.retry_delay * (2 ** attempt)
                    logger.warning(
                        f"{type(e).__name__} (attempt {attempt + 1}/{self.max_retries}), "
                        f"retrying in {wait_time:.1f}s..."
                    )
                    time.sleep(wait_time)
                else:
                    logger.error(f"达到最大重试次数 ({self.max_retries})，放弃请求")

        raise last_exception

    def close(self):
        """关闭客户端"""
        self._client.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
        return False


def create_http_client(
    proxy: Optional[str] = None,
    timeout: float = 60.0,
    max_retries: int = 3,
) -> RetryClient:
    """创建配置了连接池和重试机制的 HTTP 客户端

    Args:
        proxy: 代理地址（可选）
        timeout: 请求超时时间（秒）
        max_retries: 最大重试次数

    Returns:
        配置好的 RetryClient 实例
    """
    return RetryClient(
        proxy=proxy,
        timeout=timeout,
        max_retries=max_retries,
    )
