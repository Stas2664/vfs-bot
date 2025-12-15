# -*- coding: utf-8 -*-
"""
Модуль для отправки уведомлений в Telegram
"""

import requests
import logging
from datetime import datetime
from typing import Optional

logger = logging.getLogger(__name__)


class TelegramNotifier:
    """Класс для отправки уведомлений в Telegram"""
    
    def __init__(self, bot_token: str, chat_id: str, enabled: bool = True):
        """
        Инициализация уведомителя
        
        Args:
            bot_token: Токен бота от @BotFather
            chat_id: ID чата для отправки сообщений
            enabled: Включены ли уведомления
        """
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.enabled = enabled
        self.base_url = f"https://api.telegram.org/bot{bot_token}"
    
    def send_message(self, text: str, parse_mode: str = "HTML") -> bool:
        """
        Отправить сообщение в Telegram
        
        Args:
            text: Текст сообщения
            parse_mode: Режим парсинга (HTML или Markdown)
            
        Returns:
            True если успешно, False при ошибке
        """
        if not self.enabled:
            logger.debug("Telegram уведомления отключены")
            return False
        
        if not self.bot_token or self.bot_token == "YOUR_BOT_TOKEN_HERE":
            logger.warning("Telegram bot token не настроен")
            return False
        
        if not self.chat_id or self.chat_id == "YOUR_CHAT_ID_HERE":
            logger.warning("Telegram chat_id не настроен")
            return False
        
        try:
            url = f"{self.base_url}/sendMessage"
            payload = {
                "chat_id": self.chat_id,
                "text": text,
                "parse_mode": parse_mode
            }
            
            response = requests.post(url, json=payload, timeout=10)
            result = response.json()
            
            if result.get("ok"):
                logger.info("Telegram сообщение отправлено успешно")
                return True
            else:
                logger.error(f"Ошибка Telegram API: {result.get('description')}")
                return False
                
        except Exception as e:
            logger.error(f"Ошибка отправки в Telegram: {e}")
            return False
    
    def notify_slot_found(self, date_info: str, account: str, center: str = "Moscow"):
        """
        Уведомление о найденном слоте
        
        Args:
            date_info: Информация о дате/слоте
            account: Аккаунт, под которым найден слот
            center: Центр подачи
        """
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        message = f"""
🎉 <b>НАЙДЕН СЛОТ ДЛЯ ЗАПИСИ!</b>

📍 <b>Центр:</b> {center}
📅 <b>Информация:</b> {date_info}
👤 <b>Аккаунт:</b> {account}
🕐 <b>Время:</b> {timestamp}

⚡ Срочно заходите на сайт для бронирования!
"""
        self.send_message(message.strip())
    
    def notify_no_slots(self, account: str, center: str = "Moscow"):
        """Уведомление об отсутствии слотов (опционально)"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        message = f"ℹ️ [{timestamp}] Нет доступных слотов ({center}, {account})"
        # Обычно это не отправляем, чтобы не спамить
        logger.info(message)
    
    def notify_error(self, error: str, account: Optional[str] = None):
        """
        Уведомление об ошибке
        
        Args:
            error: Описание ошибки
            account: Аккаунт (если известен)
        """
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        account_info = f"\n👤 <b>Аккаунт:</b> {account}" if account else ""
        
        message = f"""
⚠️ <b>ОШИБКА БОТА</b>

❌ <b>Описание:</b> {error}{account_info}
🕐 <b>Время:</b> {timestamp}
"""
        self.send_message(message.strip())
    
    def notify_account_switch(self, from_account: str, to_account: str, reason: str = ""):
        """
        Уведомление о смене аккаунта
        
        Args:
            from_account: Предыдущий аккаунт
            to_account: Новый аккаунт
            reason: Причина смены
        """
        timestamp = datetime.now().strftime("%H:%M:%S")
        
        reason_info = f"\n📝 <b>Причина:</b> {reason}" if reason else ""
        
        message = f"""
🔄 <b>Смена аккаунта</b>

👤 {from_account} → {to_account}{reason_info}
🕐 {timestamp}
"""
        self.send_message(message.strip())
    
    def notify_start(self):
        """Уведомление о запуске бота"""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        message = f"""
🚀 <b>VFS Bot запущен</b>

🕐 {timestamp}
🔍 Начинаю мониторинг слотов...
"""
        self.send_message(message.strip())
    
    def notify_stop(self, reason: str = "Остановлен пользователем"):
        """Уведомление об остановке бота"""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        message = f"""
🛑 <b>VFS Bot остановлен</b>

📝 {reason}
🕐 {timestamp}
"""
        self.send_message(message.strip())


def create_notifier(config: dict) -> TelegramNotifier:
    """
    Создать экземпляр уведомителя из конфигурации
    
    Args:
        config: Словарь с настройками Telegram
        
    Returns:
        Экземпляр TelegramNotifier
    """
    return TelegramNotifier(
        bot_token=config.get("bot_token", ""),
        chat_id=config.get("chat_id", ""),
        enabled=config.get("enabled", True)
    )









