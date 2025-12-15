@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ========================================
echo   Сброс и запуск Chrome
echo ========================================
echo.

echo Закрываем Chrome...
taskkill /F /IM chrome.exe >nul 2>&1
ping 127.0.0.1 -n 3 >nul

echo Удаляем старый профиль...
if exist "%USERPROFILE%\chrome_vfs_bot" (
    rmdir /S /Q "%USERPROFILE%\chrome_vfs_bot"
    echo Профиль удален.
) else (
    echo Профиль не найден, пропускаем.
)

echo.
echo Запускаем чистый Chrome...
start "" "C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222 --user-data-dir="%USERPROFILE%\chrome_vfs_bot" --no-first-run "https://visa.vfsglobal.com/rus/ru/bgr/login"

echo.
echo ========================================
echo Chrome запущен!
echo.
echo 1. Дождитесь загрузки VFS
echo 2. Пройдите Turnstile если будет
echo 3. Когда форма входа - run_simple.bat
echo ========================================
echo.
pause
