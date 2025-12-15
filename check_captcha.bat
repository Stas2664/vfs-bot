@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ========================================
echo   Проверка типа капчи на VFS Global
echo ========================================
echo.
python check_captcha.py
pause









