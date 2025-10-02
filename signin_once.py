#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
一次性登录脚本：使用现有验证码完成登录，生成 telegram_collector.session
用法：python signin_once.py --code 94354
"""

import argparse
import asyncio
import sys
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


async def main(code: str):
    client = TelegramClient(SESSION_NAME, API_ID, API_HASH)
    await client.connect()
    try:
        try:
            await client.sign_in(PHONE_NUMBER, code)
        except SessionPasswordNeededError:
            pwd = PASSWORD or input("已开启两步验证，请输入2FA密码: ")
            await client.sign_in(password=pwd)
        me = await client.get_me()
        print(f"✅ 登录成功，欢迎 {me.first_name}。会话已保存为 {SESSION_NAME}.session")
    finally:
        await client.disconnect()


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    parser = argparse.ArgumentParser()
    parser.add_argument("--code", required=True, help="验证码，例如 94354")
    args = parser.parse_args()
    asyncio.run(main(args.code))

