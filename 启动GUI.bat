@echo off
chcp 65001 >nul
title Telegram消息收集器 - GUI版

echo.
echo ╔══════════════════════════════════════════════╗
echo ║     Telegram消息收集器 - GUI界面启动中...   ║
echo ╚══════════════════════════════════════════════╝
echo.

python collector_gui.py

if errorlevel 1 (
    echo.
    echo ❌ 启动失败！
    echo.
    echo 可能的原因：
    echo 1. 未安装Python
    echo 2. 未安装依赖包（运行 开始.bat 选择"安装依赖"）
    echo 3. 配置文件错误
    echo.
    pause
)

