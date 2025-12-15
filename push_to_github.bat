@echo off
chcp 65001 > nul
cd /d "%~dp0"

echo ========================================
echo   Загрузка VFS Bot на GitHub
echo ========================================
echo.

REM Проверяем git
git --version >nul 2>&1
if errorlevel 1 (
    echo Git не установлен!
    echo Скачайте с https://git-scm.com/download/win
    pause
    exit /b
)

REM Настраиваем git
git config --global user.email "vfs-bot@example.com"
git config --global user.name "VFS Bot"

REM Инициализируем репозиторий
if not exist ".git" (
    git init
)

REM Добавляем файлы
git add .
git commit -m "VFS Bulgaria Slot Monitor Bot"

echo.
echo ========================================
echo   Теперь нужно создать репозиторий на GitHub:
echo ========================================
echo.
echo 1. Откройте https://github.com/new
echo 2. Назовите репозиторий: vfs-bot
echo 3. Нажмите "Create repository"
echo 4. Скопируйте ссылку (https://github.com/ВАШ_ЮЗЕР/vfs-bot.git)
echo.

set /p REPO_URL="Вставьте ссылку на репозиторий: "

if "%REPO_URL%"=="" (
    echo Ссылка не введена!
    pause
    exit /b
)

REM Добавляем remote и пушим
git remote remove origin 2>nul
git remote add origin %REPO_URL%
git branch -M main
git push -u origin main

echo.
echo ========================================
echo   Готово! Бот загружен на GitHub
echo ========================================
echo.
pause

