@echo off
chcp 65001 >nul
title Telegram消息收集器

:menu
cls
echo.
echo ╔══════════════════════════════════════════════╗
echo ║     Telegram消息收集器 - 快速启动            ║
echo ╚══════════════════════════════════════════════╝
echo.
echo   【主要功能】
echo.
echo   1. 登录Telegram（首次使用）
echo   2. 开始采集消息（GUI界面）⭐ 推荐
echo   3. 静默启动GUI（无终端窗口）🔥 推荐
echo   4. 开始采集消息（终端模式）
echo.
echo   【其他功能】
echo.
echo   5. 打开配置文件
echo   6. 查看使用说明
echo   7. 安装依赖
echo   0. 退出
echo.
echo ════════════════════════════════════════════════
echo.

set /p choice=请选择 (0-7): 

if "%choice%"=="1" goto login
if "%choice%"=="2" goto collect_gui
if "%choice%"=="3" goto silent_gui
if "%choice%"=="4" goto collect_terminal
if "%choice%"=="5" goto config
if "%choice%"=="6" goto help
if "%choice%"=="7" goto install
if "%choice%"=="0" exit
goto menu

:login
cls
echo.
echo 正在启动登录界面...
echo.
python login_gui_v2.py
pause
goto menu

:collect_gui
cls
echo.
echo ══════════════════════════════════════════════
echo   启动GUI界面采集器
echo ══════════════════════════════════════════════
echo.
python collector_gui_optimized.py
goto menu

:silent_gui
cls
echo.
echo ══════════════════════════════════════════════
echo   静默启动GUI（无终端窗口）
echo ══════════════════════════════════════════════
echo.
echo   ✓ 程序将在后台启动
echo   ✓ 不显示终端窗口
echo   ✓ 只显示GUI界面
echo.
start "" pythonw.exe collector_gui_optimized.py
echo   已启动！请查看GUI窗口
echo.
timeout /t 2 >nul
goto menu

:collect_terminal
cls
echo.
echo ══════════════════════════════════════════════
echo   开始采集消息（终端模式）
echo ══════════════════════════════════════════════
echo.
echo   提示：按 Ctrl+C 停止采集
echo.
python collector_v2.py
pause
goto menu

:config
notepad config.py
goto menu

:help
notepad 使用说明.txt
goto menu

:install
cls
echo.
echo 正在安装依赖...
echo.
pip install -r requirements.txt
echo.
pause
goto menu

