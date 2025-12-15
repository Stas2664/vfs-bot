# -*- coding: utf-8 -*-
"""
Конфигурация VFS Global Bot
Скопируйте этот файл как config.py и заполните данные
"""

# Аккаунты VFS Global
VFS_ACCOUNTS = [
    {
        "email": "your_email@example.com",
        "password": "your_password",
        "name": "Account1"
    },
]

# Настройки VFS
VFS_CONFIG = {
    "base_url": "https://visa.vfsglobal.com/rus/ru/bgr",
    "login_url": "https://visa.vfsglobal.com/rus/ru/bgr/login",
    "center": "Moscow",
    "visa_category": "Short Stay",
    "sub_category": "Submission of documents",
}

# Telegram
TELEGRAM = {
    "enabled": True,
    "bot_token": "YOUR_BOT_TOKEN",  # От @BotFather
    "chat_id": "",
    "admins": [],  # Telegram User IDs
    "notify_on_slot_found": True,
    "notify_on_error": True,
    "notify_on_account_switch": False,
}

# Капча (RuCaptcha)
CAPTCHA = {
    "service": "rucaptcha",
    "api_key": "YOUR_RUCAPTCHA_API_KEY",
    "timeout": 120,
}

# Мониторинг
MONITORING = {
    "min_interval": 120,
    "max_interval": 300,
    "action_delay_min": 1.5,
    "action_delay_max": 4.0,
    "max_retries_per_account": 3,
    "page_timeout": 180,
    "queue_timeout": 600,
}

# Браузер
BROWSER = {
    "browser_type": "chromium",
    "headless": False,
    "slow_mo": 50,
    "user_agents": [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    ],
}

# Логи
LOGGING = {
    "level": "INFO",
    "log_file": "vfs_bot.log",
    "console_output": True,
}

