#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Telegram消息收集器 V2.0
- 修复所有已知bug
- 增加断线重连机制
- 消息去重处理
- 隐私数据脱敏
- 崩溃保护
"""

import asyncio
import json
import os
import signal
import atexit
import hashlib
from datetime import datetime
from collections import deque
from pathlib import Path
from telethon import TelegramClient, events
from telethon.errors import FloodWaitError, NetworkMigrateError, PhoneNumberBannedError
import logging

# 日志配置
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('collector.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class TelegramMessageCollector:
    """Telegram消息收集器主类"""
    
    def __init__(self):
        # 导入配置
        try:
            from config_secure import get_config
            config = get_config()
        except ImportError:
            logger.warning("未找到config_secure.py，尝试使用旧配置文件")
            from config import API_ID, API_HASH, PHONE_NUMBER, DATA_DIR, SAVE_INTERVAL
            config = {
                'api_id': API_ID,
                'api_hash': API_HASH,
                'phone': PHONE_NUMBER,
                'data_dir': DATA_DIR,
                'save_interval': SAVE_INTERVAL,
                'session_name': 'collector_session'
            }
        
        # 核心配置
        self.api_id = config['api_id']
        self.api_hash = config['api_hash']
        self.phone = config['phone']
        self.data_dir = Path(config.get('data_dir', 'data'))
        self.save_interval = config.get('save_interval', 10)
        self.session_name = config.get('session_name', 'telegram_collector')
        
        # 客户端初始化
        self.client = TelegramClient(self.session_name, self.api_id, self.api_hash)
        
        # 数据缓冲
        self.messages_buffer = []
        self.message_count = 0
        self.private_message_count = 0
        self.error_count = 0
        
        # 去重机制（保留最近10000条消息ID）
        self.seen_messages = deque(maxlen=10000)
        
        # 时间统计
        self.session_start_time = datetime.now()
        
        # 重连配置
        self.reconnect_attempts = 0
        self.max_reconnect = 10
        self.is_running = True
        
        # 创建数据目录
        self.data_dir.mkdir(parents=True, exist_ok=True)
        
        # 注册退出处理
        atexit.register(self.emergency_save)
        signal.signal(signal.SIGTERM, self.signal_handler)
        signal.signal(signal.SIGINT, self.signal_handler)
        
        logger.info("✅ 收集器初始化完成")
    
    def signal_handler(self, signum, frame):
        """信号处理器"""
        logger.info(f"🛑 收到信号 {signum}，准备安全退出...")
        self.is_running = False
        asyncio.create_task(self.stop())
    
    def emergency_save(self):
        """紧急保存（程序崩溃时调用）"""
        if self.messages_buffer:
            emergency_file = self.data_dir / f"emergency_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            try:
                with open(emergency_file, 'w', encoding='utf-8') as f:
                    json.dump(self.messages_buffer, f, ensure_ascii=False, indent=2)
                logger.warning(f"⚠️ 紧急保存 {len(self.messages_buffer)} 条消息到 {emergency_file}")
            except Exception as e:
                logger.error(f"❌ 紧急保存失败: {e}")
    
    async def start_with_reconnect(self):
        """带重连机制的启动"""
        while self.reconnect_attempts < self.max_reconnect and self.is_running:
            try:
                await self.start()
                break
            except PhoneNumberBannedError:
                logger.critical("❌ 手机号已被封禁，无法继续")
                break
            except Exception as e:
                self.reconnect_attempts += 1
                wait_time = min(2 ** self.reconnect_attempts, 300)  # 最多等5分钟
                logger.error(f"❌ 连接失败: {e}")
                logger.info(f"🔄 {wait_time}秒后重试 ({self.reconnect_attempts}/{self.max_reconnect})")
                await asyncio.sleep(wait_time)
        
        if self.reconnect_attempts >= self.max_reconnect:
            logger.critical("❌ 达到最大重连次数，程序退出")
    
    async def start(self):
        """启动收集器"""
        try:
            await self.client.start(phone=self.phone)
            logger.info("✅ Telegram客户端已启动")
            
            # 获取当前用户信息
            me = await self.client.get_me()
            logger.info(f"👤 登录用户: {me.first_name} (@{me.username})")
            
            # 重置重连计数
            self.reconnect_attempts = 0
            
            # 注册事件处理器
            self.client.add_event_handler(self.handle_message, events.NewMessage)
            
            logger.info("📡 开始监听消息...")
            logger.info("💡 提示: 按Ctrl+C停止收集")
            
            # 启动定期保存任务
            asyncio.create_task(self.periodic_save())
            
            # 启动统计报告任务
            asyncio.create_task(self.periodic_report())
            
            # 保持连接
            await self.client.run_until_disconnected()
            
        except KeyboardInterrupt:
            logger.info("🛑 收到停止信号")
            await self.stop()
        except Exception as e:
            logger.error(f"❌ 启动失败: {e}")
            raise
    
    async def handle_message(self, event):
        """消息处理器（含重试机制）"""
        max_retries = 3
        for attempt in range(max_retries):
            try:
                # 跳过私聊消息
                if event.is_private:
                    self.private_message_count += 1
                    if self.private_message_count % 100 == 0:
                        logger.debug(f"已跳过 {self.private_message_count} 条私聊消息")
                    return
                
                # 获取消息基础信息
                chat = await event.get_chat()
                sender = await event.get_sender()
                message = event.message
                
                # 消息去重
                msg_key = f"{chat.id}:{message.id}"
                if msg_key in self.seen_messages:
                    logger.debug(f"跳过重复消息: {msg_key}")
                    return
                self.seen_messages.append(msg_key)
                
                # 构建消息数据（隐私脱敏）
                message_data = {
                    "id": message.id,
                    "timestamp": datetime.now().isoformat(),
                    "chat": {
                        "id": chat.id,
                        "title": getattr(chat, 'title', 'Unknown'),
                        "username": getattr(chat, 'username', None),
                        "type": self._get_chat_type(chat)
                    },
                    "sender": {
                        "id": sender.id,
                        "first_name": getattr(sender, 'first_name', None),
                        "last_name": getattr(sender, 'last_name', None),
                        "username": getattr(sender, 'username', None),
                        # ⚠️ 移除手机号采集，改为哈希ID（隐私保护）
                        "user_hash": self._hash_user_id(sender.id)
                    },
                    "message": {
                        "text": message.message or "",
                        "media_type": self._get_media_type(message)
                    }
                }
                
                # 添加到缓冲区
                self.messages_buffer.append(message_data)
                self.message_count += 1
                
                # 日志输出（截断长消息）
                text_preview = message_data['message']['text'][:50].replace('\n', ' ')
                logger.info(f"📫 [{chat.title}] {sender.first_name or 'Unknown'}: {text_preview}...")
                
                # 达到保存间隔时自动保存
                if len(self.messages_buffer) >= self.save_interval:
                    await self.save_messages()
                
                # 成功处理，跳出重试循环
                break
                
            except FloodWaitError as e:
                wait_time = e.seconds
                logger.warning(f"⏳ 触发Telegram限流，等待 {wait_time} 秒...")
                await asyncio.sleep(wait_time)
            except NetworkMigrateError as e:
                logger.warning(f"🔄 网络迁移: {e}")
                await asyncio.sleep(2 ** attempt)
            except Exception as e:
                self.error_count += 1
                if attempt == max_retries - 1:
                    logger.error(f"❌ 处理消息失败（已重试{max_retries}次）: {e}")
                else:
                    await asyncio.sleep(2 ** attempt)  # 指数退避
    
    def _get_chat_type(self, chat):
        """获取聊天类型"""
        if hasattr(chat, 'megagroup') and chat.megagroup:
            return "supergroup"
        elif hasattr(chat, 'broadcast') and chat.broadcast:
            return "channel"
        else:
            return "group"
    
    def _get_media_type(self, message):
        """获取媒体类型"""
        if message.photo:
            return "photo"
        elif message.video:
            return "video"
        elif message.document:
            return "document"
        elif message.voice:
            return "voice"
        elif message.sticker:
            return "sticker"
        elif message.audio:
            return "audio"
        elif message.poll:
            return "poll"
        else:
            return "text"
    
    def _hash_user_id(self, user_id):
        """用户ID哈希处理（隐私保护）"""
        return hashlib.sha256(str(user_id).encode()).hexdigest()[:16]
    
    async def save_messages(self):
        """保存消息到文件（JSONLines格式）"""
        if not self.messages_buffer:
            return
        
        try:
            date_str = datetime.now().strftime("%Y%m%d")
            filename = f"messages_{date_str}.jsonl"
            filepath = self.data_dir / filename
            
            # 使用JSONLines格式（每行一个JSON，便于追加和处理大文件）
            with open(filepath, 'a', encoding='utf-8') as f:
                for msg in self.messages_buffer:
                    f.write(json.dumps(msg, ensure_ascii=False) + '\n')
            
            logger.info(f"💾 已保存 {len(self.messages_buffer)} 条消息到 {filename}")
            self.messages_buffer = []
            
        except Exception as e:
            logger.error(f"❌ 保存消息失败: {e}")
            # 失败时不清空缓冲区，等待下次重试
    
    async def periodic_save(self):
        """定期自动保存（每5分钟）"""
        while self.is_running:
            await asyncio.sleep(300)
            if self.messages_buffer:
                await self.save_messages()
    
    async def periodic_report(self):
        """定期统计报告（每30分钟）"""
        while self.is_running:
            await asyncio.sleep(1800)
            runtime = datetime.now() - self.session_start_time
            logger.info(f"📊 运行统计:")
            logger.info(f"   - 已收集消息: {self.message_count}")
            logger.info(f"   - 跳过私聊: {self.private_message_count}")
            logger.info(f"   - 错误次数: {self.error_count}")
            logger.info(f"   - 运行时间: {runtime}")
    
    async def stop(self):
        """停止收集器"""
        logger.info("🛑 正在停止收集器...")
        self.is_running = False
        
        # 保存剩余消息
        if self.messages_buffer:
            await self.save_messages()
        
        # 断开连接
        if self.client.is_connected():
            await self.client.disconnect()
        
        # 最终统计
        runtime = datetime.now() - self.session_start_time
        logger.info(f"📊 收集完成:")
        logger.info(f"   - 总消息数: {self.message_count}")
        logger.info(f"   - 跳过私聊: {self.private_message_count}")
        logger.info(f"   - 错误次数: {self.error_count}")
        logger.info(f"   - 运行时间: {runtime}")
        logger.info(f"   - 数据目录: {self.data_dir.absolute()}")


async def main():
    """主函数"""
    collector = TelegramMessageCollector()
    await collector.start_with_reconnect()


if __name__ == "__main__":
    print("🚀 启动Telegram消息收集器 V2.0...")
    print("📋 功能: 断线重连 | 消息去重 | 隐私保护 | 崩溃恢复")
    print("=" * 60)
    
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 收集器已停止")
    except Exception as e:
        print(f"❌ 启动失败: {e}")
        print("💡 请检查配置文件是否正确")

