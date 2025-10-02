#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
诊断脚本：仅测试发送验证码流程（不登录、不需输入）。
- 先尝试 App 内验证码
- 失败则回退短信（force_sms=True）
- 打印清晰的异常类型与信息，便于定位号码/限流/网络问题
"""

import asyncio
import sys
from telethon import TelegramClient
from telethon.errors import (
    PhoneNumberInvalidError,
    PhoneNumberBannedError,
    FloodWaitError,
)

try:
    from config import API_ID, API_HASH, PHONE_NUMBER
except Exception:
    print("❌ 未找到或未正确配置 config.py")
    sys.exit(1)

SESSION_NAME = "diagnose_session"


async def main():
    print("🔧 开始诊断: 发送验证码流程")
    print(f"平台: {sys.platform}")
    client = TelegramClient(SESSION_NAME, API_ID, API_HASH)
    try:
        await client.connect()
        print("✅ 已连接 Telegram")

        # 第一次：App 内验证码
        try:
            print("📤 尝试发送验证码（App 内）...")
            await client.send_code_request(PHONE_NUMBER)
            print("✅ 成功：App 内验证码已发送（请查看 Telegram 对话）")
            return
        except PhoneNumberInvalidError as e:
            print(f"❌ 号码格式错误/不存在: {e}")
            return
        except PhoneNumberBannedError as e:
            print(f"❌ 号码被封禁: {e}")
            return
        except FloodWaitError as e:
            print(f"⏳ 限流，需要等待 {e.seconds} 秒；尝试短信回退...")
        except Exception as e:
            print(f"⚠️ App 内发送失败：{type(e).__name__}: {e}；尝试短信回退...")

        # 第二次：短信回退
        try:
            print("📩 尝试短信回退（force_sms=True）...")
            await client.send_code_request(PHONE_NUMBER, force_sms=True)
            print("✅ 成功：短信验证码已发送（请查收短信）")
        except FloodWaitError as e:
            print(f"⏳ 短信也限流，需要等待 {e.seconds} 秒后重试")
        except Exception as e:
            print(f"❌ 短信回退失败：{type(e).__name__}: {e}")
    finally:
        await client.disconnect()
        print("🔚 诊断结束，已断开连接")


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    try:
        asyncio.run(main())
    except Exception as e:
        print(f"❌ 运行失败：{type(e).__name__}: {e}")

