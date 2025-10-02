# 📱 Telegram消息收集器

一个轻量级的Telegram消息监听工具，提供极简的GUI界面，支持多群组选择性监听。

![Version](https://img.shields.io/badge/version-2.1-blue)
![Python](https://img.shields.io/badge/python-3.8+-green)
![License](https://img.shields.io/badge/license-MIT-orange)

---

## ✨ 特性

- 🎨 **极简界面** - 灰色系设计，功能优先
- 🔍 **选择性监听** - 只监听你关心的群组
- 💾 **配置持久化** - 自动保存群组选择
- 🚀 **静默启动** - 无终端窗口，干净清爽
- ⚡ **实时显示** - 消息即时展示，无延迟
- 🔒 **隐私保护** - 所有数据本地存储

---

## 📦 安装

### 1. 克隆仓库
```bash
git clone https://github.com/NINEEK/-bot.git
cd Telegram_收集器
```

### 2. 安装依赖
```bash
pip install -r requirements.txt
```

### 3. 配置API
1. 访问 [https://my.telegram.org/apps](https://my.telegram.org/apps) 获取API密钥
2. 复制 `config_template.py` 为 `config.py`
3. 填写你的API信息：
   ```python
   API_ID = 你的API_ID
   API_HASH = "你的API_HASH"
   PHONE_NUMBER = "+你的手机号"
   ```

---

## 🚀 使用

### 方式1：静默启动（推荐）
**Windows:**
```bash
# 双击运行
静默启动.bat

# 或双击
Telegram收集器.vbs
```

### 方式2：菜单启动
```bash
# 双击运行
开始.bat

# 选择相应功能：
# 1. 首次使用需先登录
# 2. 启动GUI界面
# 3. 静默启动（无终端窗口）
```

### 方式3：命令行启动
```bash
python collector_gui_optimized.py
```

---

## 📖 使用流程

### 首次使用
1. 运行 `开始.bat`
2. 选择 `1. 登录Telegram`
3. 按提示输入手机号、验证码
4. 登录成功后返回主菜单

### 日常使用
1. 双击 `静默启动.bat`（或 `Telegram收集器.vbs`）
2. 点击 **"选择群组"** 按钮
3. 勾选要监听的群组
4. 点击 **"确认"**
5. 点击 **"开始"** 启动监听

---

## 🎯 功能说明

### 主界面
```
┌─────────────────────────────┐
│  状态：就绪                  │
│  用户：未登录                │
│  统计：0条 | 00:00:00 | 0/0群│
├─────────────────────────────┤
│ [选择群组] [开始] [暂停] [停止] │
│ [清空] [重选]                │
├─────────────────────────────┤
│                              │
│  消息显示区                  │
│                              │
└─────────────────────────────┘
```

### 按钮功能
- **选择群组**: 打开群组选择对话框
- **开始**: 开始监听选中的群组
- **暂停/恢复**: 暂停或恢复监听
- **停止**: 停止监听
- **清空**: 清空消息显示区
- **重选**: 重新选择群组

---

## 📁 文件说明

```
Telegram_收集器/
├── collector_gui_optimized.py    # 主程序（GUI版）
├── config_template.py             # 配置模板
├── requirements.txt               # Python依赖
├── 开始.bat                       # 主启动菜单
├── 静默启动.bat                   # 静默启动脚本
├── Telegram收集器.vbs             # VBS启动脚本
├── login_gui_v2.py                # 登录界面
└── README.md                      # 本文件
```

---

## ⚙️ 依赖

- Python 3.8+
- telethon >= 1.24.0
- tkinter (Python内置)

---

## 🔒 隐私与安全

- ✅ 所有数据**本地存储**，不上传任何服务器
- ✅ API密钥和手机号不包含在代码中
- ✅ Session文件加密存储
- ✅ 不保存消息内容（默认）
- ✅ 支持Telegram两步验证

---

## 🐛 常见问题

### Q: 启动后没反应？
**A:** 检查Python是否已安装，运行 `python --version` 确认。

### Q: 提示找不到模块？
**A:** 运行 `pip install -r requirements.txt` 安装依赖。

### Q: 无法登录？
**A:** 
1. 检查手机号格式（需要国际格式，如 +8613800138000）
2. 确认API密钥正确
3. 检查网络连接

### Q: 关闭时有错误信息？
**A:** 这是正常的asyncio清理警告，不影响使用。使用静默启动可以隐藏这些信息。

---

## 📝 开发说明

### 代码优化
- 从834行优化到270行（-67%）
- 极简设计，功能完整
- 异步架构，性能优秀

### 技术栈
- GUI: tkinter
- 异步: asyncio
- Telegram API: telethon

---

## 🤝 贡献

欢迎提交Issue和Pull Request！

---

## 📜 许可

MIT License

---

## 👨‍💻 作者

**库洛洛 (Kuroro)**

---

## 📮 联系方式

如有问题，请提交Issue或联系作者。

---

## 🌟 Star History

如果这个项目对你有帮助，请给个⭐️Star支持一下！

---

**Enjoy! 🎉**

