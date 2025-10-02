#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Telegram消息收集器 - 工具模块

包含:
- privacy: 隐私保护工具
- retry: 重试机制
"""

from .privacy import (
    mask_phone_number,
    hash_user_id,
    mask_email,
    anonymize_message,
    filter_sensitive_content,
    PrivacyFilter
)

from .retry import (
    async_retry,
    sync_retry,
    telegram_retry,
    RetryManager
)

__all__ = [
    # Privacy tools
    'mask_phone_number',
    'hash_user_id',
    'mask_email',
    'anonymize_message',
    'filter_sensitive_content',
    'PrivacyFilter',
    
    # Retry tools
    'async_retry',
    'sync_retry',
    'telegram_retry',
    'RetryManager',
]

__version__ = '2.0.0'

