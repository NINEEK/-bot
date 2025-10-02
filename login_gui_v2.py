#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Telegram登录工具 - 极简版
"""

import tkinter as tk
from tkinter import messagebox, ttk
import asyncio
import threading
import sys
from telethon import TelegramClient
from telethon.errors import (
    SessionPasswordNeededError,
    PhoneNumberInvalidError,
    PhoneCodeInvalidError,
    PhoneCodeExpiredError,
    PhoneNumberBannedError,
    FloodWaitError,
)

# 修复Windows上的asyncio事件循环问题
if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

# 尝试导入配置
try:
    from config import API_ID, API_HASH, PHONE_NUMBER
    try:
        from config import TELEGRAM_2FA_PASSWORD
        PASSWORD = TELEGRAM_2FA_PASSWORD
    except:
        PASSWORD = None
except:
    print("❌ 请先配置 config.py")
    exit(1)

SESSION_NAME = 'telegram_collector'


class SimpleLoginApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Telegram登录")
        self.root.geometry("400x220")
        self.root.resizable(False, False)
        
        self.client = None
        self.step = 1  # 1=发送验证码, 2=输入验证码, 3=输入2FA
        
        # 字体（保持简洁）
        self.font = ('Microsoft YaHei UI', 10)
        self.btn_font = ('Microsoft YaHei UI', 10, 'bold')
        
        self.create_widgets()
    
    def create_widgets(self):
        frame = tk.Frame(self.root, padx=24, pady=24)
        frame.pack(fill=tk.BOTH, expand=True)
        
        # 按钮（简洁版）
        self.btn = ttk.Button(
            frame,
            text="发送验证码",
            command=self.button_click
        )
        self.btn.pack(fill=tk.X, pady=(0, 16))
        
        # 输入框（单一输入，按步骤复用）
        self.label = tk.Label(frame, text="", font=self.font)
        self.label.pack(anchor='w', pady=(0, 6))
        
        self.entry_var = tk.StringVar()
        self.entry = ttk.Entry(
            frame,
            textvariable=self.entry_var
        )
        self.entry.pack(fill=tk.X)
        self.entry.pack_forget()  # 初始隐藏
        
        # 状态
        self.status = tk.Label(
            frame,
            text="点击“发送验证码”开始",
            font=self.font
        )
        self.status.pack(pady=(14, 0))
    
    def button_click(self):
        if self.step == 1:
            self.send_code()
        elif self.step == 2:
            self.login()
    
    def send_code(self):
        self.btn.config(state='disabled', text="发送中...")
        
        def run():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                loop.run_until_complete(self._send_code())
            finally:
                try:
                    pending = asyncio.all_tasks(loop)
                    for task in pending:
                        task.cancel()
                    loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
                except:
                    pass
                loop.close()
        
        threading.Thread(target=run, daemon=True).start()
    
    async def _send_code(self):
        try:
            self.status.config(text="正在连接...")
            self.root.update()
            
            self.client = TelegramClient(SESSION_NAME, API_ID, API_HASH)
            await self.client.connect()
            
            self.status.config(text="正在发送验证码...")
            self.root.update()
            
            # 优先尝试App内验证码，失败则回退到短信
            try:
                await self.client.send_code_request(PHONE_NUMBER)
            except (FloodWaitError, Exception):
                # 触发限流或其它异常时，回退短信通道
                await self.client.send_code_request(PHONE_NUMBER, force_sms=True)
            
            # 成功
            self.step = 2
            self.btn.config(state='normal', text="登录")
            self.label.config(text="验证码：")
            self.entry.config(show="")
            self.entry.pack(fill=tk.X)
            self.entry.focus()
            self.status.config(text="验证码已发送，请在Telegram查看")
            
        except Exception as e:
            self.btn.config(state='normal', text="发送验证码")
            err_type = type(e).__name__
            self.status.config(text=f"失败：{err_type}: {str(e)[:80]}")
            if self.client:
                try:
                    await self.client.disconnect()
                except:
                    pass
    
    def login(self):
        code = self.entry_var.get().strip()
        if not code:
            messagebox.showwarning("提示", "请输入验证码")
            return
        
        self.btn.config(state='disabled', text="登录中...")
        
        def run():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                loop.run_until_complete(self._login(code))
            finally:
                try:
                    pending = asyncio.all_tasks(loop)
                    for task in pending:
                        task.cancel()
                    loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
                except:
                    pass
                loop.close()
        
        threading.Thread(target=run, daemon=True).start()
    
    async def _login(self, code):
        try:
            self.status.config(text="正在登录...")
            self.root.update()
            
            try:
                await self.client.sign_in(PHONE_NUMBER, code)
            except SessionPasswordNeededError:
                # 需要2FA
                if PASSWORD:
                    await self.client.sign_in(password=PASSWORD)
                else:
                    # 切换为输入2FA
                    self.step = 3
                    self.btn.config(state='normal', text="确认")
                    self.label.config(text="2FA密码：")
                    self.entry_var.set("")
                    self.entry.config(show="*")
                    self.entry.focus()
                    self.status.config(text="请输入两步验证密码")
                    return
            
            # 登录成功
            me = await self.client.get_me()
            await self.client.disconnect()
            
            self.status.config(text=f"登录成功：{me.first_name}")
            messagebox.showinfo("成功", "登录成功！会话已保存。现在可以运行 collector_v2.py")
            self.root.destroy()
            
        except Exception as e:
            error = str(e)
            err_type = type(e).__name__
            msg = error[:80]
            if isinstance(e, PhoneCodeInvalidError) or "PHONE_CODE_INVALID" in error:
                msg = "验证码错误"
            elif isinstance(e, PhoneCodeExpiredError):
                msg = "验证码已过期"
            elif "PASSWORD_HASH_INVALID" in error:
                msg = "2FA密码错误"
            elif isinstance(e, PhoneNumberBannedError):
                msg = "账号被封禁"
            
            self.btn.config(state='normal', text="登录")
            self.status.config(text=f"失败：{err_type}: {msg}")
    
    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    try:
        app = SimpleLoginApp()
        app.run()
    except Exception as e:
        print(f"❌ 启动失败: {e}")
