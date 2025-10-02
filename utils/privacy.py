#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
隐私保护工具模块
- 数据脱敏
- 敏感信息过滤
- 符合GDPR/PIPL要求
"""

import hashlib
import re
from typing import Optional, Dict, Any


def mask_phone_number(phone: Optional[str]) -> str:
    """
    手机号脱敏
    
    示例: +8613800138000 -> +86138***38000
    
    参数:
        phone: 手机号字符串
    
    返回:
        str: 脱敏后的手机号
    """
    if not phone:
        return "***"
    
    phone = str(phone)
    if len(phone) < 7:
        return "***"
    
    return phone[:6] + '*' * (len(phone) - 9) + phone[-3:]


def hash_user_id(user_id: int, salt: str = "telegram_collector") -> str:
    """
    用户ID哈希处理（单向加密）
    
    参数:
        user_id: 用户ID
        salt: 盐值（增加安全性）
    
    返回:
        str: 哈希值（16位）
    """
    data = f"{user_id}{salt}".encode('utf-8')
    return hashlib.sha256(data).hexdigest()[:16]


def mask_email(email: Optional[str]) -> str:
    """
    邮箱脱敏
    
    示例: example@gmail.com -> ex***le@g***l.com
    
    参数:
        email: 邮箱地址
    
    返回:
        str: 脱敏后的邮箱
    """
    if not email or '@' not in email:
        return "***@***.***"
    
    local, domain = email.split('@', 1)
    
    # 本地部分脱敏
    if len(local) <= 2:
        masked_local = '***'
    else:
        masked_local = local[:2] + '*' * (len(local) - 2)
    
    # 域名部分脱敏
    if '.' in domain:
        domain_parts = domain.split('.')
        if len(domain_parts[0]) > 1:
            masked_domain = domain_parts[0][0] + '***' + domain_parts[0][-1] + '.' + '.'.join(domain_parts[1:])
        else:
            masked_domain = domain
    else:
        masked_domain = domain
    
    return f"{masked_local}@{masked_domain}"


def anonymize_message(message_data: Dict[str, Any], 
                      remove_phone: bool = True,
                      hash_user_ids: bool = True) -> Dict[str, Any]:
    """
    消息数据匿名化处理
    
    参数:
        message_data: 原始消息数据
        remove_phone: 是否移除手机号
        hash_user_ids: 是否哈希用户ID
    
    返回:
        dict: 匿名化后的消息数据
    """
    data = message_data.copy()
    
    # 处理发送者信息
    if 'sender' in data:
        sender = data['sender']
        
        # 移除或脱敏手机号
        if remove_phone and 'phone' in sender:
            if sender['phone']:
                sender['phone_masked'] = mask_phone_number(sender['phone'])
            del sender['phone']
        
        # 哈希用户ID
        if hash_user_ids and 'id' in sender:
            sender['id_hash'] = hash_user_id(sender['id'])
            # 保留原始ID供内部使用（可选）
            # sender['id_original'] = sender['id']
    
    return data


def filter_sensitive_content(text: str, 
                            remove_urls: bool = False,
                            remove_emails: bool = False,
                            remove_phones: bool = False) -> str:
    """
    过滤文本中的敏感信息
    
    参数:
        text: 原始文本
        remove_urls: 是否移除URL
        remove_emails: 是否移除邮箱
        remove_phones: 是否移除手机号
    
    返回:
        str: 过滤后的文本
    """
    if not text:
        return text
    
    # 移除URL
    if remove_urls:
        text = re.sub(r'https?://[^\s]+', '[URL_REMOVED]', text)
    
    # 移除邮箱
    if remove_emails:
        text = re.sub(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', 
                     '[EMAIL_REMOVED]', text)
    
    # 移除手机号（国际格式）
    if remove_phones:
        text = re.sub(r'\+?\d{10,15}', '[PHONE_REMOVED]', text)
    
    return text


def sanitize_filename(filename: str) -> str:
    """
    文件名安全化处理
    
    参数:
        filename: 原始文件名
    
    返回:
        str: 安全的文件名
    """
    # 移除危险字符
    safe_name = re.sub(r'[<>:"/\\|?*]', '_', filename)
    
    # 限制长度
    if len(safe_name) > 200:
        name, ext = safe_name.rsplit('.', 1) if '.' in safe_name else (safe_name, '')
        safe_name = name[:190] + ('.' + ext if ext else '')
    
    return safe_name


class PrivacyFilter:
    """隐私过滤器类"""
    
    def __init__(self, 
                 mask_phone: bool = True,
                 hash_ids: bool = True,
                 filter_urls: bool = False,
                 filter_emails: bool = False):
        """
        初始化隐私过滤器
        
        参数:
            mask_phone: 是否脱敏手机号
            hash_ids: 是否哈希用户ID
            filter_urls: 是否过滤URL
            filter_emails: 是否过滤邮箱
        """
        self.mask_phone = mask_phone
        self.hash_ids = hash_ids
        self.filter_urls = filter_urls
        self.filter_emails = filter_emails
    
    def apply(self, message_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        应用隐私过滤
        
        参数:
            message_data: 原始消息数据
        
        返回:
            dict: 过滤后的数据
        """
        # 匿名化
        filtered = anonymize_message(
            message_data,
            remove_phone=self.mask_phone,
            hash_user_ids=self.hash_ids
        )
        
        # 过滤消息文本
        if 'message' in filtered and 'text' in filtered['message']:
            filtered['message']['text'] = filter_sensitive_content(
                filtered['message']['text'],
                remove_urls=self.filter_urls,
                remove_emails=self.filter_emails
            )
        
        return filtered


# 导出主要函数
__all__ = [
    'mask_phone_number',
    'hash_user_id',
    'mask_email',
    'anonymize_message',
    'filter_sensitive_content',
    'sanitize_filename',
    'PrivacyFilter'
]


if __name__ == "__main__":
    # 测试脱敏功能
    print("🧪 测试隐私保护功能\n")
    
    # 测试手机号脱敏
    print("📱 手机号脱敏:")
    print(f"  原始: +8613800138000")
    print(f"  脱敏: {mask_phone_number('+8613800138000')}\n")
    
    # 测试邮箱脱敏
    print("📧 邮箱脱敏:")
    print(f"  原始: example@gmail.com")
    print(f"  脱敏: {mask_email('example@gmail.com')}\n")
    
    # 测试用户ID哈希
    print("🔐 用户ID哈希:")
    print(f"  原始: 123456789")
    print(f"  哈希: {hash_user_id(123456789)}\n")
    
    # 测试文本过滤
    print("🔍 敏感内容过滤:")
    text = "联系我: +8613800138000 或 test@example.com, 访问 https://example.com"
    print(f"  原始: {text}")
    filtered = filter_sensitive_content(text, 
                                       remove_urls=True, 
                                       remove_emails=True, 
                                       remove_phones=True)
    print(f"  过滤: {filtered}")

