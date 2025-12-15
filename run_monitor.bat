@echo off
chcp 65001 >nul
cd /d "%~dp0"
python vfs_bot.py --monitor
pause









