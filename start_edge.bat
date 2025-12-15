@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ========================================
echo   Запуск Edge для VFS Bot
echo ========================================
echo.

:: Закрываем Edge
taskkill /F /IM msedge.exe >nul 2>&1
timeout /t 2 >nul

:: Удаляем старый профиль
rmdir /S /Q "%USERPROFILE%\edge_vfs_bot" 2>nul

echo Запускаем Edge...

start "" "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" --remote-debugging-port=9222 --user-data-dir="%USERPROFILE%\edge_vfs_bot" --no-first-run "https://visa.vfsglobal.com/rus/ru/bgr/login"

echo.
echo ========================================
echo Edge запущен на порту 9222!
echo.
echo 1. Дождитесь загрузки VFS
echo 2. Пройдите Turnstile
echo 3. Запустите run_simple.bat
echo.
echo НЕ ЗАКРЫВАЙТЕ ЭТО ОКНО!
echo ========================================
pause

