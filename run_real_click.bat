@echo off
chcp 65001 > nul
echo ========================================
echo   VFS Bot - РЕАЛЬНЫЕ КЛИКИ МЫШИ
echo ========================================
echo.
echo ⚠️  ВАЖНО: НЕ ДВИГАЙТЕ МЫШЬ!
echo     Бот будет управлять мышью напрямую.
echo.
echo Нажмите любую клавишу для запуска...
pause > nul

cd /d "%~dp0"
python vfs_real_click.py

echo.
pause

