@echo off
chcp 65001 >nul
echo ========================================
echo   Запуск Chrome в режиме отладки
echo ========================================
echo.
echo Chrome откроется с поддержкой удаленной отладки.
echo После этого запустите run_bot.bat
echo.
echo Закройте ВСЕ окна Chrome перед запуском!
echo.
pause

start "" "C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222 --user-data-dir="%USERPROFILE%\chrome_vfs_bot"

echo.
echo Chrome запущен! Теперь запустите run_bot.bat
pause









