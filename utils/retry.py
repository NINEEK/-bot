#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
重试机制工具模块
- 装饰器模式
- 指数退避
- 自定义异常处理
"""

import asyncio
import functools
import logging
from typing import Callable, Type, Tuple, Optional

logger = logging.getLogger(__name__)


def async_retry(max_attempts: int = 3,
                delay: float = 1.0,
                backoff: float = 2.0,
                max_delay: float = 60.0,
                exceptions: Tuple[Type[Exception], ...] = (Exception,),
                on_retry: Optional[Callable] = None):
    """
    异步函数重试装饰器
    
    参数:
        max_attempts: 最大尝试次数
        delay: 初始延迟时间（秒）
        backoff: 退避倍数
        max_delay: 最大延迟时间（秒）
        exceptions: 需要重试的异常类型元组
        on_retry: 重试时的回调函数
    
    示例:
        @async_retry(max_attempts=3, delay=1, backoff=2)
        async def fetch_data():
            # 可能失败的操作
            pass
    """
    def decorator(func: Callable):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            attempt = 0
            current_delay = delay
            
            while attempt < max_attempts:
                try:
                    return await func(*args, **kwargs)
                except exceptions as e:
                    attempt += 1
                    
                    if attempt >= max_attempts:
                        logger.error(
                            f"❌ {func.__name__} 失败（已重试{max_attempts}次）: {e}"
                        )
                        raise
                    
                    # 计算延迟时间（指数退避）
                    wait_time = min(current_delay, max_delay)
                    
                    logger.warning(
                        f"⚠️ {func.__name__} 失败（第{attempt}次尝试）: {e}, "
                        f"{wait_time:.1f}秒后重试..."
                    )
                    
                    # 调用回调函数
                    if on_retry:
                        try:
                            if asyncio.iscoroutinefunction(on_retry):
                                await on_retry(attempt, e)
                            else:
                                on_retry(attempt, e)
                        except Exception as callback_error:
                            logger.error(f"重试回调函数出错: {callback_error}")
                    
                    # 等待后重试
                    await asyncio.sleep(wait_time)
                    current_delay *= backoff
            
            # 理论上不会到达这里
            raise RuntimeError(f"{func.__name__} 重试逻辑异常")
        
        return wrapper
    return decorator


def sync_retry(max_attempts: int = 3,
               delay: float = 1.0,
               backoff: float = 2.0,
               max_delay: float = 60.0,
               exceptions: Tuple[Type[Exception], ...] = (Exception,)):
    """
    同步函数重试装饰器
    
    参数:
        max_attempts: 最大尝试次数
        delay: 初始延迟时间（秒）
        backoff: 退避倍数
        max_delay: 最大延迟时间（秒）
        exceptions: 需要重试的异常类型元组
    """
    def decorator(func: Callable):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            attempt = 0
            current_delay = delay
            
            while attempt < max_attempts:
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    attempt += 1
                    
                    if attempt >= max_attempts:
                        logger.error(
                            f"❌ {func.__name__} 失败（已重试{max_attempts}次）: {e}"
                        )
                        raise
                    
                    wait_time = min(current_delay, max_delay)
                    
                    logger.warning(
                        f"⚠️ {func.__name__} 失败（第{attempt}次尝试）: {e}, "
                        f"{wait_time:.1f}秒后重试..."
                    )
                    
                    import time
                    time.sleep(wait_time)
                    current_delay *= backoff
            
            raise RuntimeError(f"{func.__name__} 重试逻辑异常")
        
        return wrapper
    return decorator


class RetryManager:
    """重试管理器类"""
    
    def __init__(self, 
                 max_attempts: int = 3,
                 delay: float = 1.0,
                 backoff: float = 2.0):
        """
        初始化重试管理器
        
        参数:
            max_attempts: 最大尝试次数
            delay: 初始延迟
            backoff: 退避倍数
        """
        self.max_attempts = max_attempts
        self.delay = delay
        self.backoff = backoff
        self.attempt_count = {}
    
    async def execute_async(self, 
                           func: Callable,
                           *args,
                           exceptions: Tuple[Type[Exception], ...] = (Exception,),
                           **kwargs):
        """
        执行异步函数（带重试）
        
        参数:
            func: 要执行的异步函数
            *args: 函数位置参数
            exceptions: 需要重试的异常
            **kwargs: 函数关键字参数
        
        返回:
            函数执行结果
        """
        func_name = func.__name__
        attempt = 0
        current_delay = self.delay
        
        while attempt < self.max_attempts:
            try:
                result = await func(*args, **kwargs)
                
                # 成功后重置计数
                if func_name in self.attempt_count:
                    del self.attempt_count[func_name]
                
                return result
                
            except exceptions as e:
                attempt += 1
                self.attempt_count[func_name] = attempt
                
                if attempt >= self.max_attempts:
                    logger.error(f"❌ {func_name} 执行失败（已重试{self.max_attempts}次）")
                    raise
                
                logger.warning(
                    f"⏳ {func_name} 失败，{current_delay}秒后重试 "
                    f"({attempt}/{self.max_attempts})"
                )
                
                await asyncio.sleep(current_delay)
                current_delay *= self.backoff
    
    def get_attempt_count(self, func_name: str) -> int:
        """
        获取函数的重试次数
        
        参数:
            func_name: 函数名
        
        返回:
            int: 重试次数
        """
        return self.attempt_count.get(func_name, 0)


# Telethon专用重试装饰器
def telegram_retry(max_attempts: int = 3):
    """
    Telegram API调用专用重试装饰器
    处理FloodWaitError等特定异常
    """
    from telethon.errors import (
        FloodWaitError, 
        NetworkMigrateError,
        PhoneMigrateError,
        TimedOutError
    )
    
    def decorator(func: Callable):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            attempt = 0
            
            while attempt < max_attempts:
                try:
                    return await func(*args, **kwargs)
                    
                except FloodWaitError as e:
                    # Telegram限流，必须等待指定时间
                    wait_time = e.seconds
                    logger.warning(
                        f"⏳ Telegram限流，必须等待 {wait_time} 秒"
                    )
                    await asyncio.sleep(wait_time)
                    attempt += 1
                    
                except (NetworkMigrateError, PhoneMigrateError) as e:
                    # 网络迁移，等待后重试
                    logger.warning(f"🔄 网络迁移: {e}")
                    await asyncio.sleep(2 ** attempt)
                    attempt += 1
                    
                except TimedOutError:
                    # 超时，指数退避
                    wait_time = min(2 ** attempt, 30)
                    logger.warning(f"⏰ 请求超时，{wait_time}秒后重试")
                    await asyncio.sleep(wait_time)
                    attempt += 1
                    
                except Exception as e:
                    # 其他异常
                    attempt += 1
                    if attempt >= max_attempts:
                        logger.error(f"❌ {func.__name__} 失败: {e}")
                        raise
                    await asyncio.sleep(2 ** attempt)
            
            raise RuntimeError(f"{func.__name__} 重试失败")
        
        return wrapper
    return decorator


# 导出
__all__ = [
    'async_retry',
    'sync_retry',
    'telegram_retry',
    'RetryManager'
]


if __name__ == "__main__":
    # 测试重试机制
    import random
    
    @async_retry(max_attempts=3, delay=0.5, backoff=2)
    async def unstable_function():
        """模拟不稳定的函数"""
        if random.random() < 0.7:
            raise ConnectionError("网络错误")
        return "成功"
    
    async def test():
        print("🧪 测试重试机制\n")
        try:
            result = await unstable_function()
            print(f"✅ 结果: {result}")
        except Exception as e:
            print(f"❌ 最终失败: {e}")
    
    asyncio.run(test())

