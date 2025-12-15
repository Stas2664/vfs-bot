@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ========================================
echo   Поиск и запуск Chrome
echo ========================================
echo.

:: Закрываем Chrome
taskkill /F /IM chrome.exe >nul 2>&1
timeout /t 2 >nul

:: Удаляем старый профиль
rmdir /S /Q "%USERPROFILE%\chrome_vfs_bot" 2>nul

:: Ищем Chrome в разных местах
set CHROME_PATH=

if exist "C:\Program Files\Google\Chrome\Application\chrome.exe" (
    set CHROME_PATH=C:\Program Files\Google\Chrome\Application\chrome.exe
)
if exist "C:\Program Files (x86)\Google\Chrome\Application\chrome.exe" (
    set CHROME_PATH=C:\Program Files (x86)\Google\Chrome\Application\chrome.exe
)
if exist "%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe" (
    set CHROME_PATH=%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe
)

if "%CHROME_PATH%"=="" (
    echo Chrome не найден!
    echo Укажите путь к chrome.exe вручную
    pause
    exit /b 1
)

echo Найден Chrome: %CHROME_PATH%
echo.
echo Запускаем Chrome...

start "" "%CHROME_PATH%" --remote-debugging-port=9222 --user-data-dir="%USERPROFILE%\chrome_vfs_bot" --no-first-run --disable-background-mode "https://visa.vfsglobal.com/rus/ru/bgr/login"

echo.
echo ========================================
echo Chrome запущен на порту 9222!
echo.
echo 1. Дождитесь загрузки VFS в браузере
echo 2. Пройдите Turnstile если появится
echo 3. Когда увидите форму входа:
echo    запустите run_simple.bat
echo.
echo НЕ ЗАКРЫВАЙТЕ ЭТО ОКНО!
echo ========================================
echo.
pause

