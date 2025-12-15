@echo off
chcp 65001 > nul
echo ========================================
echo   VFS Bot - UNDETECTED CHROME
echo ========================================
echo.
echo Этот бот использует undetected-chromedriver
echo который НЕ ДЕТЕКТИТСЯ как автоматизация!
echo.
echo + Реальный клик мышью по Turnstile
echo + Если не сработает - RuCaptcha API
echo.
echo Нажмите любую клавишу для запуска...
pause > nul

cd /d "%~dp0"
python vfs_undetected.py

echo.
pause

