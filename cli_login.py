#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Telegram 命令行登录（GUI兜底）
用途：当 GUI 启动异常时，使用本脚本完成登录，生成会话文件 telegram_collector.session
"""

import asyncio
import sys
from getpass import getpass

from telethon import TelegramClient
from telethon.errors import SessionPasswordNeededError


try:
    from config import API_ID, API_HASH, PHONE_NUMBER
    try:
        from config import TELEGRAM_2FA_PASSWORD as _PWD
        PASSWORD = _PWD
    except Exception:
        PASSWORD = None
except Exception:
    print("❌ 请先在 config.py 配置 API_ID / API_HASH / PHONE_NUMBER")
    sys.exit(1)

SESSION_NAME = "telegram_collector"


async def main():
    print("🔧 正在连接 Telegram...")
    client = TelegramClient(SESSION_NAME, API_ID, API_HASH)
    await client.connect()

    print("📤 正在发送验证码...")
    await client.send_code_request(PHONE_NUMBER)

    code = input("请输入验证码: ").strip()
    try:
        await client.sign_in(PHONE_NUMBER, code)
    except SessionPasswordNeededError:
        pwd = PASSWORD or getpass("已开启两步验证，请输入2FA密码: ")
        await client.sign_in(password=pwd)

    me = await client.get_me()
    await client.disconnect()
    print(f"✅ 登录成功，欢迎 {me.first_name}，会话已保存为 {SESSION_NAME}.session")


if __name__ == "__main__":
    try:
        if sys.platform == "win32":
            asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n已取消")
    except Exception as e:
        print(f"❌ 失败: {type(e).__name__}: {e}")

