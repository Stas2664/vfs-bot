@echo off
chcp 65001 > nul
echo ========================================
echo   VFS Telegram Bot
echo ========================================
echo.
echo Этот бот работает через Telegram!
echo.
echo Команды в Telegram:
echo   /start  - запустить мониторинг
echo   /stop   - остановить
echo   /status - статус
echo   /check  - проверить сейчас
echo.

cd /d "%~dp0"
python telegram_bot.py

echo.
pause

