@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ========================================
echo   VFS Bot - Полный автомат
echo ========================================
echo.
echo Бот сам:
echo - Откроет браузер
echo - Пройдёт очередь
echo - Решит Turnstile и reCAPTCHA
echo - Введёт логин/пароль
echo - Проверит слоты
echo.

python vfs_auto.py
pause

