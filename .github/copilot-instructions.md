## 快速上手（给 AI 代理的工作指引）

下面是让 AI 代理快速在此仓库中开展有意义修改、修复与新增功能所需的可执行信息和约定。保持简短、具体、以文件为准。

### 项目概览（大图）
- 这是一个基于 Telethon 的 Telegram 消息采集器。主程序为 `collector_v2.py`，封装为 `TelegramMessageCollector` 类，负责连接、监听 `events.NewMessage`、去重、隐私化并以 JSON Lines 格式写入 `data/messages_YYYYMMDD.jsonl`。
- 配置来自 `config_secure.py`（优先）或回退到 `config.py`。会话（session）文件生成在工程根（如 `telegram_collector.session`）。
- 提供 GUI/脚本启动器：`开始.bat` / `启动GUI.bat`，以及登录工具 `login_gui_v2.py`。

### 关键文件和职责
- `collector_v2.py` — 主要逻辑：连接、事件回调、缓冲、定期保存与上报、重连策略、错误处理（见 `FloodWaitError`, `NetworkMigrateError`, `PhoneNumberBannedError`）。
- `config.py` / `config_secure.py` — API_ID/API_HASH/PHONE_NUMBER 等敏感配置。`config_secure.py` 如存在，模块应导出 `get_config()` 返回键为 `'api_id','api_hash','phone','data_dir','save_interval','session_name'` 的字典。
- `data/` — 存放 `messages_YYYYMMDD.jsonl`，每行一个 JSON。不要改变格式（单行 JSON 有利于追加和外部处理）。
- `collector.log` — 日志文件（utf-8）。新增日志行时遵循已有 logger 格式。

### 运行、调试与常用命令
- 开发/调试（PowerShell）：
  ```powershell
  python .\collector_v2.py
  ```
- 使用一键启动（Windows）：双击 `开始.bat`，选择交互项：1 登陆、2 开始采集。
- 若编辑配置后要重新生成 session，请删除现有 `*.session` 文件并重启脚本。

### 项目约定与可发现的模式（不做假设）
- 数据格式：单行 JSON（JSON Lines）。保存函数为 `TelegramMessageCollector.save_messages()`，AI 修改请保持逐行写入逻辑并写入 `self.data_dir / messages_YYYYMMDD.jsonl`。
- 隐私处理：仓库中使用 `_hash_user_id()` 将 `sender.id` 哈希为 `user_hash`（sha256 前 16 字符）。任何新增导出、日志或测试请勿恢复或直接输出明文用户 ID 或手机号。
- 重连与容错：使用指数退避（2**attempt，最大300秒），且在 `PhoneNumberBannedError` 时停止。修改重连逻辑请保持原有上限 `max_reconnect` 的意图或明确文档化理由。
- 异常处理：对 `FloodWaitError` 需要等待 `e.seconds`；对网络迁移（`NetworkMigrateError`）采用短退避并重试；记录 `self.error_count`。

### 修改时的具体提示（示例）
- 如果要调整保存频率，修改 `config.py` 中的 `SAVE_INTERVAL` 或通过 `config_secure.get_config()` 返回不同的 `save_interval`。
- 添加新字段到消息 JSON：在 `collector_v2.py` 的 `message_data` 构造处修改，确保 `save_messages()` 能序列化该字段并且不引入阻塞 I/O（可移动到后台任务）。
- 若增加单元测试，聚焦于 `save_messages()`（写入 JSONL）、`_hash_user_id()`（稳定性）与 `handle_message()` 的去重/缓冲逻辑。仓库当前无测试框架。

### 安全与敏感信息
- 绝不在版本库中提交明文 API_KEY / API_HASH / PHONE_NUMBER。项目已把真实值放在 `config.py`（本地副本），生产或共享 PR 中常见做法是确保 `config_secure.py` 不被提交并在 CI 中注入。
- AI 代理若要生成或修改示例配置，请使用占位符值，并在提交说明中提醒开发者填写真实密钥。

### 代码风格与小习惯
- 使用 `logging` 模块输出信息，新增日志使用现有格式（时间 - 级别 - 消息）。
- 避免在事件处理器中做阻塞操作。已有机制是将周期性任务用 `asyncio.create_task()` 调度。
- 去重使用 `collections.deque(maxlen=10000)` 并构造 `msg_key = f"{chat.id}:{message.id}"`，修改去重策略请保持相同语义（避免重复写入）。

### 修改合并（给 AI 的 PR 建议）
- 在更改行为（如隐私、保存路径、session 名称）时，更新 `README.txt` 中的相应说明。
- 对于涉及敏感数据或行为变化（例如：导出完整用户 ID、增加第三方上传），在 PR 描述里写明风险、回滚步骤与测试用例。

如果本说明有遗漏或需要把某些函数摘录为更明确的 contract（输入/输出/错误模式），请告诉我要补充的文件或关注点。
