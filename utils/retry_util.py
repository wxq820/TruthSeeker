"""
重试工具模块
封装 tenacity 提供统一的请求重试机制
"""

import asyncio
from functools import wraps
from typing import Callable, Type, Union, Optional
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    before_sleep_log,
    after_log
)
import logging

logger = logging.getLogger(__name__)


# 常见的可重试异常
RETRYABLE_EXCEPTIONS = (
    TimeoutError,
    ConnectionError,
    Exception  # 暂时允许所有，后续细化
)


def async_retry_with_log(
    max_attempts: int = 3,
    min_wait: float = 1.0,
    max_wait: float = 10.0,
    exceptions: tuple = RETRYABLE_EXCEPTIONS
):
    """
    异步重试装饰器（带日志）
    
    Args:
        max_attempts: 最大尝试次数
        min_wait: 最小等待时间（秒）
        max_wait: 最大等待时间（秒）
        exceptions: 需要重试的异常类型
    """
    return retry(
        stop=stop_after_attempt(max_attempts),
        wait=wait_exponential(multiplier=1, min=min_wait, max=max_wait),
        retry=retry_if_exception_type(exceptions),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        after=after_log(logger, logging.INFO),
        reraise=True
    )


def sync_retry_with_log(
    max_attempts: int = 3,
    min_wait: float = 1.0,
    max_wait: float = 10.0,
    exceptions: tuple = RETRYABLE_EXCEPTIONS
):
    """
    同步重试装饰器（带日志）
    """
    return retry(
        stop=stop_after_attempt(max_attempts),
        wait=wait_exponential(multiplier=1, min=min_wait, max=max_wait),
        retry=retry_if_exception_type(exceptions),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        after=after_log(logger, logging.INFO),
        reraise=True
    )


class RetryHandler:
    """重试处理器"""
    
    def __init__(
        self,
        max_attempts: int = 3,
        base_delay: float = 1.0,
        max_delay: float = 60.0
    ):
        self.max_attempts = max_attempts
        self.base_delay = base_delay
        self.max_delay = max_delay
    
    async def execute_async(self, func: Callable, *args, **kwargs):
        """执行异步函数，自动重试"""
        last_exception = None
        
        for attempt in range(self.max_attempts):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                last_exception = e
                if attempt < self.max_attempts - 1:
                    delay = min(
                        self.base_delay * (2 ** attempt),
                        self.max_delay
                    )
                    logger.warning(
                        f"Attempt {attempt + 1}/{self.max_attempts} failed: {e}. "
                        f"Retrying in {delay:.1f}s..."
                    )
                    await asyncio.sleep(delay)
                else:
                    logger.error(f"All {self.max_attempts} attempts failed")
        
        raise last_exception
    
    def execute_sync(self, func: Callable, *args, **kwargs):
        """执行同步函数，自动重试"""
        last_exception = None
        
        for attempt in range(self.max_attempts):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                last_exception = e
                if attempt < self.max_attempts - 1:
                    delay = min(
                        self.base_delay * (2 ** attempt),
                        self.max_delay
                    )
                    logger.warning(
                        f"Attempt {attempt + 1}/{self.max_attempts} failed: {e}. "
                        f"Retrying in {delay:.1f}s..."
                    )
                    import time
                    time.sleep(delay)
                else:
                    logger.error(f"All {self.max_attempts} attempts failed")
        
        raise last_exception


def is_rate_limit_error(exception: Exception) -> bool:
    """判断是否是限流错误"""
    error_str = str(exception).lower()
    return any(keyword in error_str for keyword in [
        "429", "rate limit", "too many requests", "rate_limit",
        "请求过于频繁"
    ])


def is_timeout_error(exception: Exception) -> bool:
    """判断是否是超时错误"""
    error_str = str(exception).lower()
    return any(keyword in error_str for keyword in [
        "timeout", "timed out", "deadline exceeded", "超时"
    ])
