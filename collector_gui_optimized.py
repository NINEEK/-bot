#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Telegram消息收集器 - 极简版
270行代码，完整功能
- 群组选择监听
- 实时消息显示
- 配置自动保存
- 极简灰色界面
"""

import tkinter as tk
from tkinter import scrolledtext, messagebox
import asyncio
import threading
import sys
import json
from datetime import datetime
from pathlib import Path
from collections import deque

from telethon import TelegramClient, events

if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

# 极简配色
C = {
    'bg': '#E0E0E0', 'surface': '#F0F0F0', 'text': '#000000',
    'gray': '#666666', 'btn': '#D0D0D0', 'btn_act': '#B0B0B0', 'hl': '#0078D7'
}


class Collector:
    """采集器核心"""
    
    def __init__(self, callback, chat_ids=None):
        from config import API_ID, API_HASH, PHONE_NUMBER
        self.api_id, self.api_hash, self.phone = API_ID, API_HASH, PHONE_NUMBER
        self.client = None
        self.callback = callback
        self.chat_ids = set(chat_ids or [])
        self.seen = deque(maxlen=10000)
        self.count = 0
        self.paused = False
        self.running = False
    
    async def get_chats(self):
        """获取群组列表"""
        if not self.client:
            self.client = TelegramClient('telegram_collector', self.api_id, self.api_hash)
            await self.client.start(phone=self.phone)
        
        dialogs = await self.client.get_dialogs()
        return [{'id': d.id, 'title': d.title, 'unread': d.unread_count}
                for d in dialogs if d.is_group or d.is_channel]
    
    async def start(self):
        """启动"""
        self.running = True
        self.client = TelegramClient('telegram_collector', self.api_id, self.api_hash)
        await self.client.start(phone=self.phone)
        
        me = await self.client.get_me()
        self.callback('user', me.first_name)
        
        self.client.add_event_handler(self.on_message, events.NewMessage)
        await self.client.run_until_disconnected()
    
    async def on_message(self, e):
        """消息处理"""
        if self.paused or e.is_private:
            return
        
        chat = await e.get_chat()
        if self.chat_ids and chat.id not in self.chat_ids:
            return
        
        msg_id = f"{chat.id}:{e.message.id}"
        if msg_id in self.seen:
            return
        self.seen.append(msg_id)
        
        sender = await e.get_sender()
        self.count += 1
        
        self.callback('msg', {
            'chat': getattr(chat, 'title', 'Unknown'),
            'sender': getattr(sender, 'first_name', 'Unknown'),
            'text': e.message.text or '',
            'count': self.count
        })
    
    async def stop(self):
        """停止"""
        self.running = False
        if self.client and self.client.is_connected():
            try:
                await self.client.disconnect()
            except Exception:
                pass


class GUI:
    """GUI界面"""
    
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Telegram 收集器")
        self.root.geometry("380x680")
        self.root.resizable(True, True)
        self.root.minsize(320, 500)
        self.root.configure(bg=C['bg'])
        
        self.collector = None
        self.running = False
        self.start_time = None
        self.msg_count = 0
        self.chats = []
        self.selected_ids = []
        self.config_file = Path('chat_selection.json')
        
        self._create_ui()
        self._load_config()
        if self.selected_ids:
            self.btn_start.config(state='normal')
        self._update_stats()
    
    def _create_ui(self):
        """创建界面"""
        # 顶部信息
        top = tk.Frame(self.root, bg=C['surface'], relief=tk.GROOVE, bd=1)
        top.pack(fill=tk.X, padx=8, pady=8)
        
        info = tk.Frame(top, bg=C['surface'])
        info.pack(padx=8, pady=6)
        
        self.lbl_status = tk.Label(info, text="就绪", font=('Microsoft YaHei UI', 9), 
                                   fg=C['text'], bg=C['surface'])
        self.lbl_status.pack(anchor='w')
        
        self.lbl_user = tk.Label(info, text="未登录", font=('Microsoft YaHei UI', 8), 
                                 fg=C['gray'], bg=C['surface'])
        self.lbl_user.pack(anchor='w', pady=(2, 0))
        
        self.lbl_stats = tk.Label(info, text="0条 | 00:00:00 | 0/0群", 
                                  font=('Microsoft YaHei UI', 8), fg=C['gray'], bg=C['surface'])
        self.lbl_stats.pack(anchor='w', pady=(2, 0))
        
        # 按钮区
        btn_frame = tk.Frame(self.root, bg=C['bg'])
        btn_frame.pack(fill=tk.X, padx=8, pady=(0, 8))
        
        row1 = tk.Frame(btn_frame, bg=C['bg'])
        row1.pack(fill=tk.X, pady=2)
        
        self._btn('选择群组', row1, self._select_chats).pack(side=tk.LEFT, padx=2)
        self.btn_start = self._btn('开始', row1, self._start, state='disabled')
        self.btn_start.pack(side=tk.LEFT, padx=2)
        self.btn_pause = self._btn('暂停', row1, self._pause, state='disabled')
        self.btn_pause.pack(side=tk.LEFT, padx=2)
        self.btn_stop = self._btn('停止', row1, self._stop, state='disabled')
        self.btn_stop.pack(side=tk.LEFT, padx=2)
        
        row2 = tk.Frame(btn_frame, bg=C['bg'])
        row2.pack(fill=tk.X, pady=(4, 0))
        
        self._btn('清空', row2, self._clear).pack(side=tk.LEFT, padx=2)
        self._btn('重选', row2, self._reset).pack(side=tk.LEFT, padx=2)
        
        # 消息区
        msg_frame = tk.Frame(self.root, bg=C['bg'])
        msg_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 8))
        
        self.txt = scrolledtext.ScrolledText(msg_frame, font=('Consolas', 9), 
                                             bg='#FFF', fg=C['text'], wrap=tk.WORD,
                                             state='disabled', relief=tk.SUNKEN, bd=1, padx=6, pady=6)
        self.txt.pack(fill=tk.BOTH, expand=True)
        
        # 文本样式
        self.txt.tag_config('t', foreground=C['gray'], font=('Microsoft YaHei UI', 8))
        self.txt.tag_config('c', foreground=C['text'], font=('Microsoft YaHei UI', 8))
        self.txt.tag_config('s', foreground=C['gray'], font=('Microsoft YaHei UI', 8))
        
        self._add_sys("就绪")
        self._add_sys("选择群组后开始")
    
    def _btn(self, text, parent, cmd, state='normal'):
        """创建按钮"""
        return tk.Button(parent, text=text, font=('Microsoft YaHei UI', 8), bg=C['btn'], 
                        fg=C['text'], activebackground=C['btn_act'], relief=tk.RAISED, 
                        command=cmd, bd=1, state=state)
    
    def _add_msg(self, chat, sender, text):
        """添加消息"""
        self.txt.config(state='normal')
        t = datetime.now().strftime('%H:%M')
        self.txt.insert('end', f"[{t}] ", 't')
        self.txt.insert('end', f"{chat}\n", 'c')
        self.txt.insert('end', f"@{sender}: {text}\n{'─'*35}\n", 't')
        self.txt.see('end')
        self.txt.config(state='disabled')
        
        # 限制300行
        if int(self.txt.index('end-1c').split('.')[0]) > 300:
            self.txt.config(state='normal')
            self.txt.delete('1.0', '50.0')
            self.txt.config(state='disabled')
    
    def _add_sys(self, text):
        """系统消息"""
        self.txt.config(state='normal')
        t = datetime.now().strftime('%H:%M')
        self.txt.insert('end', f"[{t}] {text}\n{'─'*35}\n", 's')
        self.txt.see('end')
        self.txt.config(state='disabled')
    
    def _callback(self, event, data):
        """后台回调"""
        self.root.after(0, lambda: self._handle(event, data))
    
    def _handle(self, event, data):
        """处理回调"""
        if event == 'user':
            self.lbl_user.config(text=data)
        elif event == 'msg':
            self.msg_count = data['count']
            self._add_msg(data['chat'], data['sender'], data['text'][:100])
    
    def _start(self):
        """开始"""
        if not self.selected_ids:
            messagebox.showwarning("提示", "请先选择群组")
            return
        
        self.collector = Collector(self._callback, self.selected_ids)
        self.start_time = datetime.now()
        self.msg_count = 0
        
        def run():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                loop.run_until_complete(self.collector.start())
            finally:
                loop.close()
        
        threading.Thread(target=run, daemon=True).start()
        
        self.running = True
        self.lbl_status.config(text="运行中")
        self.btn_start.config(state='disabled')
        self.btn_pause.config(state='normal')
        self.btn_stop.config(state='normal')
        self._add_sys("已启动")
    
    def _pause(self):
        """暂停/恢复"""
        if not self.collector:
            return
        
        if self.collector.paused:
            self.collector.paused = False
            self.btn_pause.config(text="暂停")
            self.lbl_status.config(text="运行中")
            self._add_sys("已恢复")
        else:
            self.collector.paused = True
            self.btn_pause.config(text="恢复")
            self.lbl_status.config(text="已暂停")
            self._add_sys("已暂停")
    
    def _stop(self):
        """停止"""
        if not self.collector:
            return
        
        def stop():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                loop.run_until_complete(self.collector.stop())
            except Exception:
                pass
            finally:
                try:
                    # 清理所有未完成的任务
                    pending = asyncio.all_tasks(loop)
                    for task in pending:
                        task.cancel()
                    loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
                except Exception:
                    pass
                finally:
                    loop.close()
        
        threading.Thread(target=stop, daemon=True).start()
        
        self.running = False
        self.lbl_status.config(text="已停止")
        self.btn_start.config(state='normal')
        self.btn_pause.config(state='disabled')
        self.btn_stop.config(state='disabled')
        self._add_sys("已停止")
    
    def _clear(self):
        """清空"""
        self.txt.config(state='normal')
        self.txt.delete(1.0, tk.END)
        self.txt.config(state='disabled')
        self._add_sys("已清空")
    
    def _reset(self):
        """重选"""
        if self.running:
            messagebox.showinfo("提示", "请先停止")
            return
        
        self.selected_ids = []
        self.btn_start.config(state='disabled')
        if self.config_file.exists():
            self.config_file.unlink()
        self._select_chats()
    
    def _select_chats(self):
        """选择群组"""
        if self.running:
            messagebox.showinfo("提示", "请先停止")
            return
        
        dlg = tk.Toplevel(self.root)
        dlg.title("选择群组")
        dlg.geometry("320x450")
        dlg.resizable(False, False)
        dlg.configure(bg=C['bg'])
        dlg.transient(self.root)
        dlg.grab_set()
        
        tk.Label(dlg, text="选择要监听的群组", font=('Microsoft YaHei UI', 9),
                fg=C['text'], bg=C['bg']).pack(pady=8)
        
        tip = tk.Label(dlg, text="正在加载...", font=('Microsoft YaHei UI', 8),
                      fg=C['gray'], bg=C['bg'])
        tip.pack(pady=10)
        
        frame = tk.Frame(dlg, bg=C['bg'])
        frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=(0, 10))
        
        scroll = tk.Scrollbar(frame)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        
        lst = tk.Listbox(frame, font=('Microsoft YaHei UI', 8), bg='#FFF', fg=C['text'],
                        selectmode=tk.MULTIPLE, selectbackground=C['hl'], selectforeground='white',
                        yscrollcommand=scroll.set, relief=tk.SUNKEN, bd=1)
        lst.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll.config(command=lst.yview)
        
        def confirm():
            sel = lst.curselection()
            if not sel:
                messagebox.showwarning("提示", "请至少选择一个")
                return
            
            self.selected_ids = [self.chats[i]['id'] for i in sel]
            self._save_config()
            self.btn_start.config(state='normal')
            messagebox.showinfo("成功", f"已选择 {len(self.selected_ids)} 个群组")
            dlg.destroy()
        
        tk.Button(dlg, text="确认", font=('Microsoft YaHei UI', 8), bg=C['btn'], fg=C['text'],
                 activebackground=C['btn_act'], relief=tk.RAISED, command=confirm, bd=1).pack(
                 fill=tk.X, padx=15, pady=(0, 15))
        
        def load():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                temp = Collector(lambda *a: None)
                chats = loop.run_until_complete(temp.get_chats())
                
                # 安全更新GUI
                def update():
                    if dlg.winfo_exists():
                        populate(chats)
                dlg.after(0, update)
            except Exception as ex:
                def error():
                    if dlg.winfo_exists():
                        tip.config(text="加载失败\n请先登录Telegram")
                dlg.after(0, error)
            finally:
                loop.close()
        
        def populate(chats):
            if not dlg.winfo_exists():
                return
            self.chats = chats
            tip.config(text=f"共 {len(chats)} 个群组，勾选要监听的：")
            for i, c in enumerate(chats):
                txt = c['title']
                if c['unread'] > 0:
                    txt += f"  ({c['unread']}未读)"
                lst.insert(tk.END, txt)
                if c['id'] in self.selected_ids:
                    lst.selection_set(i)
        
        threading.Thread(target=load, daemon=True).start()
    
    def _update_stats(self):
        """更新统计"""
        if self.running and self.start_time:
            t = datetime.now() - self.start_time
            h, m, s = int(t.total_seconds()//3600), int((t.total_seconds()%3600)//60), int(t.total_seconds()%60)
            stats = f"{self.msg_count}条 | {h:02d}:{m:02d}:{s:02d} | {len(self.selected_ids)}/{len(self.chats)}群"
        else:
            stats = f"{self.msg_count}条 | 00:00:00 | {len(self.selected_ids)}/{len(self.chats) if self.chats else 0}群"
        
        self.lbl_stats.config(text=stats)
        self.root.after(1000, self._update_stats)
    
    def _load_config(self):
        """加载配置"""
        try:
            if self.config_file.exists():
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    self.selected_ids = json.load(f).get('selected_chat_ids', [])
        except:
            self.selected_ids = []
    
    def _save_config(self):
        """保存配置"""
        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump({'selected_chat_ids': self.selected_ids, 
                          'last_update': datetime.now().isoformat()}, f, ensure_ascii=False, indent=2)
        except:
            pass
    
    def run(self):
        """运行"""
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.mainloop()
    
    def _on_close(self):
        """关闭"""
        if self.running and self.collector:
            if messagebox.askokcancel("确认", "正在运行，确定退出？"):
                # 先停止collector
                if self.collector.client and self.collector.client.is_connected():
                    def cleanup():
                        loop = asyncio.new_event_loop()
                        asyncio.set_event_loop(loop)
                        try:
                            loop.run_until_complete(self.collector.stop())
                        except Exception:
                            pass
                        finally:
                            try:
                                pending = asyncio.all_tasks(loop)
                                for task in pending:
                                    task.cancel()
                                loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
                            except Exception:
                                pass
                            finally:
                                loop.close()
                                # 确保在主线程中销毁GUI
                                self.root.after(100, self.root.quit)
                    
                    threading.Thread(target=cleanup, daemon=True).start()
                else:
                    self.root.destroy()
        else:
            self.root.destroy()


if __name__ == "__main__":
    try:
        GUI().run()
    except Exception as e:
        print(f"启动失败: {e}")
        import traceback
        traceback.print_exc()

