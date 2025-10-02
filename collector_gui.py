#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Telegram消息收集器 - GUI版本（极简风格）
提供可视化界面，实时查看消息流和统计数据
"""

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import asyncio
import threading
import sys
import json
from datetime import datetime, timedelta
from pathlib import Path
from collections import deque
import logging

from telethon import TelegramClient, events
from telethon.errors import FloodWaitError, PhoneNumberBannedError

# Windows异步修复
if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

# 日志配置
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('collector.log', encoding='utf-8'),
    ]
)
logger = logging.getLogger(__name__)

# 极简单色配色（功能优先）
COLORS = {
    'bg': '#E0E0E0',           # 浅灰背景
    'surface': '#F0F0F0',      # 更浅灰
    'text': '#000000',         # 黑色文字
    'text_gray': '#666666',    # 深灰文字
    'border': '#999999',       # 灰色边框
    'btn': '#D0D0D0',          # 按钮灰
    'btn_active': '#B0B0B0',   # 按钮按下
    'highlight': '#0078D7',    # 选中高亮（唯一彩色）
}


class CollectorCore:
    """采集器核心逻辑（后台线程）"""
    
    def __init__(self, gui_callback, selected_chat_ids=None):
        # 导入配置
        try:
            from config import API_ID, API_HASH, PHONE_NUMBER, DATA_DIR, SAVE_INTERVAL
            self.api_id = API_ID
            self.api_hash = API_HASH
            self.phone = PHONE_NUMBER
            self.data_dir = Path(DATA_DIR)
            self.save_interval = SAVE_INTERVAL
        except ImportError as e:
            raise Exception(f"配置文件加载失败: {e}")
        
        self.session_name = 'telegram_collector'
        self.client = None
        self.gui_callback = gui_callback  # GUI回调函数
        
        # 数据缓冲
        self.messages_buffer = []
        self.message_count = 0
        self.private_message_count = 0
        
        # 去重
        self.seen_messages = deque(maxlen=10000)
        
        # 状态
        self.is_running = False
        self.is_paused = False
        self.start_time = None
        
        # 群组过滤（核心新增）
        self.selected_chat_ids = set(selected_chat_ids) if selected_chat_ids else set()
        
        # 确保数据目录存在
        self.data_dir.mkdir(parents=True, exist_ok=True)
    
    async def get_all_chats(self):
        """获取所有群组和频道列表"""
        try:
            if not self.client:
                self.client = TelegramClient(self.session_name, self.api_id, self.api_hash)
                await self.client.start(phone=self.phone)
            
            dialogs = await self.client.get_dialogs()
            
            chat_list = []
            for dialog in dialogs:
                # 只获取群组和频道（排除私聊）
                if dialog.is_group or dialog.is_channel:
                    chat_list.append({
                        'id': dialog.id,
                        'title': dialog.title,
                        'username': dialog.entity.username if hasattr(dialog.entity, 'username') else None,
                        'type': 'group' if dialog.is_group else 'channel',
                        'unread': dialog.unread_count
                    })
            
            return chat_list
        except Exception as e:
            logger.error(f"获取群组列表失败: {e}")
            raise
    
    async def start(self):
        """启动采集器"""
        try:
            self.is_running = True
            self.start_time = datetime.now()
            
            # 创建客户端
            self.client = TelegramClient(self.session_name, self.api_id, self.api_hash)
            await self.client.start(phone=self.phone)
            
            # 获取用户信息
            me = await self.client.get_me()
            self.gui_callback('status', f"已登录: {me.first_name}")
            self.gui_callback('user', me.first_name)
            
            # 注册事件处理器
            self.client.add_event_handler(self.handle_message, events.NewMessage)
            
            # 启动定期保存
            asyncio.create_task(self.periodic_save())
            
            # 保持连接
            await self.client.run_until_disconnected()
            
        except Exception as e:
            logger.error(f"启动失败: {e}")
            self.gui_callback('error', f"启动失败: {str(e)}")
            self.is_running = False
    
    async def handle_message(self, event):
        """消息处理"""
        if self.is_paused:
            return
        
        try:
            # 跳过私聊
            if event.is_private:
                self.private_message_count += 1
                return
            
            # 获取消息信息
            chat = await event.get_chat()
            
            # 群组过滤（核心逻辑）
            if self.selected_chat_ids and chat.id not in self.selected_chat_ids:
                return  # 不在监听列表，直接忽略
            
            sender = await event.get_sender()
            message = event.message
            
            # 去重
            msg_key = f"{chat.id}:{message.id}"
            if msg_key in self.seen_messages:
                return
            self.seen_messages.append(msg_key)
            
            # 构建消息数据
            message_data = {
                "id": message.id,
                "timestamp": datetime.now().isoformat(),
                "chat": {
                    "id": chat.id,
                    "title": getattr(chat, 'title', 'Unknown'),
                    "username": getattr(chat, 'username', None),
                },
                "sender": {
                    "id": sender.id if sender else None,
                    "first_name": getattr(sender, 'first_name', None),
                    "username": getattr(sender, 'username', None),
                },
                "message": {
                    "text": message.text or "",
                    "media_type": "text" if not message.media else str(type(message.media).__name__)
                }
            }
            
            # 添加到缓冲区
            self.messages_buffer.append(message_data)
            self.message_count += 1
            
            # 通知GUI更新
            self.gui_callback('message', {
                'chat': message_data['chat']['title'],
                'sender': message_data['sender']['first_name'] or 'Unknown',
                'text': message_data['message']['text'][:100],
                'count': self.message_count
            })
            
        except Exception as e:
            logger.error(f"处理消息失败: {e}")
    
    async def periodic_save(self):
        """定期保存（已禁用）"""
        # 暂时禁用自动保存功能
        pass
    
    def save_messages(self):
        """保存消息到文件（已禁用）"""
        # 暂时禁用保存功能
        pass
    
    async def stop(self):
        """停止采集器"""
        self.is_running = False
        
        # 保存剩余消息
        if self.messages_buffer:
            self.save_messages()
        
        # 断开连接
        if self.client:
            await self.client.disconnect()
        
        self.gui_callback('status', "已停止")
    
    def pause(self):
        """暂停采集"""
        self.is_paused = True
        self.gui_callback('status', "已暂停")
    
    def resume(self):
        """恢复采集"""
        self.is_paused = False
        self.gui_callback('status', "运行中")


class CollectorGUI:
    """GUI主窗口 - 95后复古风格（手机屏幕）"""
    
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Telegram 收集器")
        self.root.geometry("380x680")  # 默认尺寸
        self.root.resizable(True, True)  # 允许调整大小
        self.root.minsize(320, 500)  # 最小尺寸
        self.root.configure(bg=COLORS['bg'])
        
        # 样式配置
        self.style = ttk.Style()
        self.style.theme_use('clam')
        
        # 字体配置（精简）
        self.font_title = ('Microsoft YaHei UI', 11, 'bold')
        self.font_normal = ('Microsoft YaHei UI', 9)
        self.font_small = ('Microsoft YaHei UI', 8)
        self.font_mono = ('Consolas', 9)
        
        # 状态数据
        self.user_name = "未登录"
        self.status_text = "就绪"
        self.message_count = 0
        self.start_time = None
        
        # 采集器核心
        self.collector = None
        self.collector_thread = None
        self.is_running = False
        
        # 群组选择
        self.all_chats = []  # 所有群组列表
        self.selected_chat_ids = []  # 选中的群组ID
        self.chat_config_file = Path('chat_selection.json')  # 配置文件
        
        # 创建界面
        self.create_widgets()
        
        # 加载上次的群组选择
        self.load_chat_selection()
        
        # 如果有保存的群组选择，启用开始按钮
        if self.selected_chat_ids:
            self.start_btn.config(state='normal')
        
        # 启动GUI更新循环
        self.update_stats()
    
    def create_widgets(self):
        """创建GUI组件 - 95后复古风格（手机布局）"""
        
        # ===== 顶部信息栏（极简）=====
        top_frame = tk.Frame(self.root, bg=COLORS['surface'], relief=tk.GROOVE, bd=1)
        top_frame.pack(fill=tk.X, padx=8, pady=8, expand=False)
        
        info_content = tk.Frame(top_frame, bg=COLORS['surface'])
        info_content.pack(fill=tk.X, padx=8, pady=6)
        
        # 状态显示
        self.status_label = tk.Label(
            info_content,
            text="就绪",
            font=self.font_normal,
            fg=COLORS['text'],
            bg=COLORS['surface']
        )
        self.status_label.pack(anchor='w')
        
        # 用户
        self.user_label = tk.Label(
            info_content,
            text="未登录",
            font=self.font_small,
            fg=COLORS['text_gray'],
            bg=COLORS['surface']
        )
        self.user_label.pack(anchor='w', pady=(2, 0))
        
        # 统计
        self.stats_label = tk.Label(
            info_content,
            text="0条 | 00:00:00 | 0/0群",
            font=self.font_small,
            fg=COLORS['text_gray'],
            bg=COLORS['surface']
        )
        self.stats_label.pack(anchor='w', pady=(2, 0))
        
        # ===== 控制按钮区（极简）=====
        btn_frame = tk.Frame(self.root, bg=COLORS['bg'])
        btn_frame.pack(fill=tk.X, padx=8, pady=(0, 8), expand=False)
        
        # 按钮行1
        row1 = tk.Frame(btn_frame, bg=COLORS['bg'])
        row1.pack(fill=tk.X, pady=2)
        
        self.select_btn = tk.Button(
            row1,
            text="选择群组",
            font=self.font_small,
            bg=COLORS['btn'],
            fg=COLORS['text'],
            activebackground=COLORS['btn_active'],
            relief=tk.RAISED,
            command=self.show_chat_selector,
            bd=1
        )
        self.select_btn.pack(side=tk.LEFT, padx=2)
        
        self.start_btn = tk.Button(
            row1,
            text="开始",
            font=self.font_small,
            bg=COLORS['btn'],
            fg=COLORS['text'],
            activebackground=COLORS['btn_active'],
            relief=tk.RAISED,
            command=self.start_collection,
            bd=1,
            state='disabled'
        )
        self.start_btn.pack(side=tk.LEFT, padx=2)
        
        self.pause_btn = tk.Button(
            row1,
            text="暂停",
            font=self.font_small,
            bg=COLORS['btn'],
            fg=COLORS['text'],
            activebackground=COLORS['btn_active'],
            relief=tk.RAISED,
            command=self.pause_collection,
            bd=1,
            state='disabled'
        )
        self.pause_btn.pack(side=tk.LEFT, padx=2)
        
        self.stop_btn = tk.Button(
            row1,
            text="停止",
            font=self.font_small,
            bg=COLORS['btn'],
            fg=COLORS['text'],
            activebackground=COLORS['btn_active'],
            relief=tk.RAISED,
            command=self.stop_collection,
            bd=1,
            state='disabled'
        )
        self.stop_btn.pack(side=tk.LEFT, padx=2)
        
        # 按钮行2（工具按钮）
        row2 = tk.Frame(btn_frame, bg=COLORS['bg'])
        row2.pack(fill=tk.X, pady=(4, 0))
        
        self.clear_btn = tk.Button(
            row2,
            text="清空",
            font=self.font_small,
            bg=COLORS['btn'],
            fg=COLORS['text'],
            activebackground=COLORS['btn_active'],
            relief=tk.RAISED,
            command=self.clear_messages,
            bd=1
        )
        self.clear_btn.pack(side=tk.LEFT, padx=2)
        
        self.reset_btn = tk.Button(
            row2,
            text="重选群组",
            font=self.font_small,
            bg=COLORS['btn'],
            fg=COLORS['text'],
            activebackground=COLORS['btn_active'],
            relief=tk.RAISED,
            command=self.reset_selection,
            bd=1
        )
        self.reset_btn.pack(side=tk.LEFT, padx=2)
        
        # ===== 消息显示区（极简）=====
        msg_frame = tk.Frame(self.root, bg=COLORS['bg'])
        msg_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 8))  # expand=True 关键！
        
        # 消息文本区域
        self.message_text = scrolledtext.ScrolledText(
            msg_frame,
            font=self.font_mono,
            bg='#FFFFFF',
            fg=COLORS['text'],
            wrap=tk.WORD,
            state='disabled',
            relief=tk.SUNKEN,
            bd=1,
            padx=6,
            pady=6
        )
        self.message_text.pack(fill=tk.BOTH, expand=True)
        
        # 配置文本标签（极简黑灰）
        self.message_text.tag_config('time', foreground=COLORS['text_gray'], font=self.font_small)
        self.message_text.tag_config('chat', foreground=COLORS['text'], font=self.font_small)
        self.message_text.tag_config('sender', foreground=COLORS['text_gray'], font=self.font_small)
        self.message_text.tag_config('text', foreground=COLORS['text'], font=self.font_small)
        self.message_text.tag_config('system', foreground=COLORS['text_gray'], font=self.font_small)
        
        # 初始提示
        self.add_system_message("就绪")
        self.add_system_message("选择群组后开始")
    
    def add_message(self, chat, sender, text):
        """添加消息到显示区（手机屏幕优化）"""
        self.message_text.config(state='normal')
        
        time_str = datetime.now().strftime('%H:%M')
        
        # 紧凑型消息格式（适合手机）
        self.message_text.insert('end', f"[{time_str}] ", 'time')
        self.message_text.insert('end', f"{chat}\n", 'chat')
        self.message_text.insert('end', f"@{sender}: ", 'sender')
        self.message_text.insert('end', f"{text}\n", 'text')
        self.message_text.insert('end', f"{'─' * 35}\n", 'time')  # 分隔线
        
        self.message_text.see('end')
        self.message_text.config(state='disabled')
        
        # 限制显示行数（手机屏幕保留300行）
        lines = int(self.message_text.index('end-1c').split('.')[0])
        if lines > 300:
            self.message_text.config(state='normal')
            self.message_text.delete('1.0', '50.0')
            self.message_text.config(state='disabled')
    
    def add_system_message(self, text):
        """添加系统消息"""
        self.message_text.config(state='normal')
        time_str = datetime.now().strftime('%H:%M')
        self.message_text.insert('end', f"[{time_str}] ", 'time')
        self.message_text.insert('end', f"{text}\n", 'system')
        self.message_text.insert('end', f"{'─' * 35}\n", 'time')
        self.message_text.see('end')
        self.message_text.config(state='disabled')
    
    def gui_callback(self, event_type, data):
        """采集器回调函数（从后台线程调用）"""
        # 使用线程安全的方式更新GUI
        self.root.after(0, self._handle_callback, event_type, data)
    
    def _handle_callback(self, event_type, data):
        """处理回调（在主线程中）"""
        if event_type == 'status':
            self.status_text = data
            self.status_label.config(text=data)
            
        elif event_type == 'user':
            self.user_name = data
            self.user_label.config(text=data)
            
        elif event_type == 'message':
            self.message_count = data['count']
            self.add_message(data['chat'], data['sender'], data['text'])
            
        elif event_type == 'error':
            self.add_system_message(f"错误: {data}")
            messagebox.showerror("错误", data)
    
    def start_collection(self):
        """开始采集"""
        if self.is_running:
            return
        
        # 检查是否选择了群组
        if not self.selected_chat_ids:
            messagebox.showwarning("提示", "请先选择要监听的群组！")
            return
        
        try:
            # 创建采集器（传入选中的群组ID）
            self.collector = CollectorCore(self.gui_callback, self.selected_chat_ids)
            self.start_time = datetime.now()
            self.message_count = 0
            
            # 启动后台线程
            def run_collector():
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    loop.run_until_complete(self.collector.start())
                except Exception as e:
                    logger.error(f"采集器异常: {e}")
                    self.gui_callback('error', str(e))
                finally:
                    loop.close()
            
            self.collector_thread = threading.Thread(target=run_collector, daemon=True)
            self.collector_thread.start()
            
            # 更新状态
            self.is_running = True
            self.status_label.config(text="运行中")
            self.start_btn.config(state='disabled')
            self.pause_btn.config(state='normal', text="暂停")
            self.stop_btn.config(state='normal')
            
            self.add_system_message("已启动")
            
        except Exception as e:
            messagebox.showerror("启动失败", f"无法启动采集器:\n{str(e)}")
    
    def pause_collection(self):
        """暂停/恢复采集"""
        if not self.is_running or not self.collector:
            return
        
        if self.collector.is_paused:
            # 恢复
            self.collector.resume()
            self.pause_btn.config(text="暂停")
            self.status_label.config(text="运行中")
            self.add_system_message("已恢复")
        else:
            # 暂停
            self.collector.pause()
            self.pause_btn.config(text="恢复")
            self.status_label.config(text="已暂停")
            self.add_system_message("已暂停")
    
    def stop_collection(self):
        """停止采集"""
        if not self.is_running or not self.collector:
            return
        
        # 异步停止
        def stop_async():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                loop.run_until_complete(self.collector.stop())
            finally:
                loop.close()
        
        threading.Thread(target=stop_async, daemon=True).start()
        
        # 更新状态
        self.is_running = False
        self.status_label.config(text="已停止")
        self.start_btn.config(state='normal')
        self.pause_btn.config(state='disabled')
        self.stop_btn.config(state='disabled')
        
        self.add_system_message("已停止")
    
    def open_settings(self):
        """打开设置"""
        messagebox.showinfo("设置", "设置功能开发中...")
    
    def update_stats(self):
        """更新统计信息"""
        if self.is_running and self.start_time:
            # 计算运行时长
            elapsed = datetime.now() - self.start_time
            hours = int(elapsed.total_seconds() // 3600)
            minutes = int((elapsed.total_seconds() % 3600) // 60)
            seconds = int(elapsed.total_seconds() % 60)
            
            selected_count = len(self.selected_chat_ids)
            total_count = len(self.all_chats)
            stats_text = f"{self.message_count}条 | {hours:02d}:{minutes:02d}:{seconds:02d} | {selected_count}/{total_count}群"
        else:
            selected_count = len(self.selected_chat_ids)
            total_count = len(self.all_chats) if self.all_chats else 0
            stats_text = f"{self.message_count}条 | 00:00:00 | {selected_count}/{total_count}群"
        
        self.stats_label.config(text=stats_text)
        
        # 每秒更新一次
        self.root.after(1000, self.update_stats)
    
    def run(self):
        """运行GUI"""
        # 窗口关闭事件
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.root.mainloop()
    
    def on_closing(self):
        """窗口关闭处理"""
        if self.is_running:
            if messagebox.askokcancel("确认退出", "采集器正在运行，确定要退出吗？"):
                self.stop_collection()
                self.root.after(500, self.root.destroy)
        else:
            self.root.destroy()
    
    def clear_messages(self):
        """清空消息显示"""
        self.message_text.config(state='normal')
        self.message_text.delete(1.0, tk.END)
        self.message_text.config(state='disabled')
        self.add_system_message("已清空")
    
    def reset_selection(self):
        """重新选择群组"""
        if self.is_running:
            messagebox.showinfo("提示", "请先停止监听")
            return
        
        # 清空选择
        self.selected_chat_ids = []
        self.start_btn.config(state='disabled')
        
        # 删除配置文件
        if self.chat_config_file.exists():
            self.chat_config_file.unlink()
        
        # 打开选择对话框
        self.show_chat_selector()
    
    def show_chat_selector(self):
        """显示群组选择对话框"""
        if self.is_running:
            messagebox.showinfo("提示", "请先停止监听再选择群组")
            return
        
        # 创建对话框
        selector = tk.Toplevel(self.root)
        selector.title("选择群组")
        selector.geometry("320x450")
        selector.resizable(False, False)
        selector.configure(bg=COLORS['bg'])
        selector.transient(self.root)
        selector.grab_set()
        
        # 标题
        title_label = tk.Label(
            selector,
            text="选择要监听的群组",
            font=self.font_normal,
            fg=COLORS['text'],
            bg=COLORS['bg']
        )
        title_label.pack(pady=8)
        
        # 提示信息
        tip_label = tk.Label(
            selector,
            text="正在加载群组列表...",
            font=self.font_small,
            fg=COLORS['text_gray'],
            bg=COLORS['bg']
        )
        tip_label.pack(pady=10)
        
        # 群组列表容器
        list_frame = tk.Frame(selector, bg=COLORS['bg'])
        list_frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=(0, 10))
        
        # 滚动条
        scrollbar = tk.Scrollbar(list_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Listbox（极简样式）
        listbox = tk.Listbox(
            list_frame,
            font=self.font_small,
            bg='#FFFFFF',
            fg=COLORS['text'],
            selectmode=tk.MULTIPLE,
            selectbackground=COLORS['highlight'],
            selectforeground='white',
            yscrollcommand=scrollbar.set,
            relief=tk.SUNKEN,
            bd=1
        )
        listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=listbox.yview)
        
        # 底部按钮
        btn_bottom = tk.Frame(selector, bg=COLORS['bg'])
        btn_bottom.pack(fill=tk.X, padx=15, pady=(0, 15))
        
        def confirm_selection():
            """确认选择"""
            selected_indices = listbox.curselection()
            if not selected_indices:
                messagebox.showwarning("提示", "请至少选择一个群组")
                return
            
            # 更新选中的群组ID
            self.selected_chat_ids = [self.all_chats[i]['id'] for i in selected_indices]
            
            # 保存配置
            self.save_chat_selection()
            
            # 启用开始按钮
            self.start_btn.config(state='normal')
            
            # 提示
            count = len(self.selected_chat_ids)
            messagebox.showinfo("成功", f"已选择 {count} 个群组")
            
            selector.destroy()
        
        confirm_btn = tk.Button(
            btn_bottom,
            text="确认",
            font=self.font_small,
            bg=COLORS['btn'],
            fg=COLORS['text'],
            activebackground=COLORS['btn_active'],
            relief=tk.RAISED,
            command=confirm_selection,
            bd=1
        )
        confirm_btn.pack(fill=tk.X)
        
        # 异步加载群组列表
        def load_chats():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                # 创建临时采集器获取群组
                temp_collector = CollectorCore(lambda *args: None)
                chats = loop.run_until_complete(temp_collector.get_all_chats())
                
                # 更新GUI（在主线程）
                selector.after(0, lambda c=chats: populate_list(c))
                
            except Exception as ex:
                error_msg = str(ex)[:50]
                selector.after(0, lambda msg=error_msg: tip_label.config(
                    text=f"加载失败: {msg}\n请先登录Telegram",
                    fg=COLORS['text']
                ))
            finally:
                loop.close()
        
        def populate_list(chats):
            """填充群组列表"""
            self.all_chats = chats
            tip_label.config(text=f"共 {len(chats)} 个群组/频道，勾选要监听的：")
            
            # 添加到listbox
            for i, chat in enumerate(chats):
                # 显示格式：群组名 (未读数)
                display_text = f"{chat['title']}"
                if chat['unread'] > 0:
                    display_text += f"  ({chat['unread']}条未读)"
                
                listbox.insert(tk.END, display_text)
                
                # 如果之前选中过，自动勾选
                if chat['id'] in self.selected_chat_ids:
                    listbox.selection_set(i)
        
        # 启动加载线程
        threading.Thread(target=load_chats, daemon=True).start()
    
    def load_chat_selection(self):
        """加载上次的群组选择"""
        try:
            if self.chat_config_file.exists():
                with open(self.chat_config_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.selected_chat_ids = data.get('selected_chat_ids', [])
                    logger.info(f"已加载群组配置: {len(self.selected_chat_ids)}个群组")
        except Exception as e:
            logger.warning(f"加载群组配置失败: {e}")
            self.selected_chat_ids = []
    
    def save_chat_selection(self):
        """保存群组选择"""
        try:
            data = {
                'selected_chat_ids': self.selected_chat_ids,
                'last_update': datetime.now().isoformat()
            }
            with open(self.chat_config_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            logger.info(f"已保存群组配置: {len(self.selected_chat_ids)}个群组")
        except Exception as e:
            logger.error(f"保存群组配置失败: {e}")


if __name__ == "__main__":
    try:
        app = CollectorGUI()
        app.run()
    except Exception as e:
        print(f"❌ 启动失败: {e}")
        import traceback
        traceback.print_exc()

