# -*- coding: utf-8 -*-
"""
VFS Telegram Bot
Управление ботом через Telegram
"""

import asyncio
import logging
import sys
import time
import threading
from datetime import datetime

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, ConversationHandler, ContextTypes, filters

# Импортируем VFS бота
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.common.exceptions import NoSuchElementException

from config import VFS_ACCOUNTS, VFS_CONFIG, TELEGRAM, CAPTCHA

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger(__name__)

# Глобальные переменные
bot_running = False
check_thread = None
last_status = "Не запущен"
checks_count = 0
selected_account = 0  # Индекс выбранного аккаунта

# Состояния для добавления аккаунта
WAITING_EMAIL, WAITING_PASSWORD = range(2)
new_account_data = {}


def is_admin(user_id: int) -> bool:
    """Проверка является ли пользователь админом"""
    admins = TELEGRAM.get("admins", [])
    if not admins:  # Если список пустой - все админы
        return True
    return user_id in admins


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /start - главное меню"""
    user_id = update.effective_user.id
    
    if not is_admin(user_id):
        await update.message.reply_text(
            "⛔ У вас нет доступа к этому боту.\n\n"
            f"Ваш ID: `{user_id}`\n"
            "Попросите админа добавить вас.",
            parse_mode='Markdown'
        )
        return
    
    keyboard = [
        [InlineKeyboardButton("🚀 Запустить мониторинг", callback_data="run")],
        [InlineKeyboardButton("🔄 Проверить сейчас", callback_data="check")],
        [InlineKeyboardButton("📊 Статус", callback_data="status")],
        [InlineKeyboardButton("👤 Выбрать аккаунт", callback_data="select_account")],
        [InlineKeyboardButton("🛑 Остановить", callback_data="stop")],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        f"🇧🇬 *VFS Bulgaria Slot Monitor*\n\n"
        f"Текущий аккаунт: `{VFS_ACCOUNTS[selected_account]['email']}`\n"
        f"Статус: {'🟢 Работает' if bot_running else '🔴 Остановлен'}\n\n"
        f"Выберите действие:",
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )


async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик кнопок"""
    global bot_running, check_thread, last_status, selected_account
    
    query = update.callback_query
    await query.answer()
    
    if query.data == "run":
        if bot_running:
            await query.edit_message_text("⚠️ Бот уже запущен!")
            return
        
        bot_running = True
        last_status = "Запущен"
        
        await query.edit_message_text(
            f"🚀 *Мониторинг запущен!*\n\n"
            f"Аккаунт: `{VFS_ACCOUNTS[selected_account]['email']}`\n"
            f"Интервал: каждые 5 минут\n\n"
            f"Отправьте /start для меню",
            parse_mode='Markdown'
        )
        
        # Запускаем проверку
        check_thread = threading.Thread(
            target=run_checker, 
            args=(context, update.effective_chat.id)
        )
        check_thread.daemon = True
        check_thread.start()
        
    elif query.data == "stop":
        bot_running = False
        last_status = "Остановлен"
        await query.edit_message_text("🛑 Мониторинг остановлен.\n\nОтправьте /start для меню")
        
    elif query.data == "status":
        status_emoji = "🟢" if bot_running else "🔴"
        await query.edit_message_text(
            f"{status_emoji} *Статус бота*\n\n"
            f"Состояние: {last_status}\n"
            f"Проверок: {checks_count}\n"
            f"Аккаунт: `{VFS_ACCOUNTS[selected_account]['email']}`\n"
            f"Время: {datetime.now().strftime('%H:%M:%S')}\n\n"
            f"Отправьте /start для меню",
            parse_mode='Markdown'
        )
        
    elif query.data == "check":
        await query.edit_message_text("🔄 Запускаю проверку...")
        
        result = do_single_check()
        
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text=f"*Результат проверки:*\n\n{result}\n\nОтправьте /start для меню",
            parse_mode='Markdown'
        )
        
    elif query.data == "select_account":
        # Показываем список аккаунтов
        keyboard = []
        for i, acc in enumerate(VFS_ACCOUNTS):
            check = "✅ " if i == selected_account else ""
            keyboard.append([
                InlineKeyboardButton(
                    f"{check}{acc['email']}", 
                    callback_data=f"account_{i}"
                ),
                InlineKeyboardButton("🗑", callback_data=f"delete_{i}")
            ])
        keyboard.append([InlineKeyboardButton("➕ Добавить аккаунт", callback_data="add_account")])
        keyboard.append([InlineKeyboardButton("◀️ Назад", callback_data="back")])
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        await query.edit_message_text(
            "👤 *Выберите аккаунт:*\n\n"
            "Нажмите на аккаунт чтобы выбрать\n"
            "🗑 - удалить аккаунт",
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )
    
    elif query.data == "add_account":
        await query.edit_message_text(
            "📧 *Добавление аккаунта*\n\n"
            "Введите email:",
            parse_mode='Markdown'
        )
        return WAITING_EMAIL
    
    elif query.data.startswith("delete_"):
        idx = int(query.data.split("_")[1])
        if len(VFS_ACCOUNTS) <= 1:
            await query.answer("Нельзя удалить последний аккаунт!", show_alert=True)
        else:
            deleted = VFS_ACCOUNTS.pop(idx)
            global selected_account
            if selected_account >= len(VFS_ACCOUNTS):
                selected_account = 0
            await query.answer(f"Удалён: {deleted['email']}")
            # Обновляем список
            keyboard = []
            for i, acc in enumerate(VFS_ACCOUNTS):
                check = "✅ " if i == selected_account else ""
                keyboard.append([
                    InlineKeyboardButton(f"{check}{acc['email']}", callback_data=f"account_{i}"),
                    InlineKeyboardButton("🗑", callback_data=f"delete_{i}")
                ])
            keyboard.append([InlineKeyboardButton("➕ Добавить аккаунт", callback_data="add_account")])
            keyboard.append([InlineKeyboardButton("◀️ Назад", callback_data="back")])
            reply_markup = InlineKeyboardMarkup(keyboard)
            await query.edit_message_text("👤 *Выберите аккаунт:*", reply_markup=reply_markup, parse_mode='Markdown')
        
    elif query.data.startswith("account_"):
        selected_account = int(query.data.split("_")[1])
        await query.edit_message_text(
            f"✅ Выбран аккаунт:\n`{VFS_ACCOUNTS[selected_account]['email']}`\n\n"
            f"Отправьте /start для меню",
            parse_mode='Markdown'
        )
        
    elif query.data == "back":
        # Возврат в главное меню
        keyboard = [
            [InlineKeyboardButton("🚀 Запустить мониторинг", callback_data="run")],
            [InlineKeyboardButton("🔄 Проверить сейчас", callback_data="check")],
            [InlineKeyboardButton("📊 Статус", callback_data="status")],
            [InlineKeyboardButton("👤 Выбрать аккаунт", callback_data="select_account")],
            [InlineKeyboardButton("🛑 Остановить", callback_data="stop")],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await query.edit_message_text(
            f"🇧🇬 *VFS Bulgaria Slot Monitor*\n\n"
            f"Текущий аккаунт: `{VFS_ACCOUNTS[selected_account]['email']}`\n"
            f"Статус: {'🟢 Работает' if bot_running else '🔴 Остановлен'}\n\n"
            f"Выберите действие:",
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )


async def receive_email(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Получение email для нового аккаунта"""
    global new_account_data
    
    email = update.message.text.strip()
    
    if "@" not in email:
        await update.message.reply_text("❌ Неверный формат email. Попробуйте снова:")
        return WAITING_EMAIL
    
    new_account_data['email'] = email
    
    await update.message.reply_text(
        f"📧 Email: `{email}`\n\n"
        f"🔑 Теперь введите пароль:",
        parse_mode='Markdown'
    )
    return WAITING_PASSWORD


async def receive_password(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Получение пароля для нового аккаунта"""
    global new_account_data
    
    password = update.message.text.strip()
    
    # Добавляем аккаунт
    new_account = {
        "email": new_account_data['email'],
        "password": password,
        "name": f"Account{len(VFS_ACCOUNTS) + 1}"
    }
    VFS_ACCOUNTS.append(new_account)
    
    # Очищаем временные данные
    new_account_data = {}
    
    # Удаляем сообщение с паролем для безопасности
    try:
        await update.message.delete()
    except:
        pass
    
    await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text=f"✅ *Аккаунт добавлен!*\n\n"
             f"Email: `{new_account['email']}`\n\n"
             f"Отправьте /start для меню",
        parse_mode='Markdown'
    )
    return ConversationHandler.END


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отмена добавления аккаунта"""
    global new_account_data
    new_account_data = {}
    
    await update.message.reply_text(
        "❌ Добавление отменено.\n\nОтправьте /start для меню"
    )
    return ConversationHandler.END


def run_checker(context, chat_id):
    """Основной цикл проверки"""
    global bot_running, last_status, checks_count
    
    # Отправляем сообщение о старте
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    
    while bot_running:
        try:
            checks_count += 1
            last_status = f"Проверка #{checks_count}..."
            
            result = do_single_check()
            
            if "СЛОТ НАЙДЕН" in result:
                # Отправляем уведомление!
                loop.run_until_complete(
                    context.bot.send_message(
                        chat_id=chat_id, 
                        text=f"🎉🎉🎉\n\n*СЛОТ НАЙДЕН!*\n\n{result}",
                        parse_mode='Markdown'
                    )
                )
                last_status = "СЛОТ НАЙДЕН!"
            else:
                last_status = f"Проверка #{checks_count}: {result[:50]}"
            
            # Ждём 5 минут
            for i in range(300):
                if not bot_running:
                    break
                time.sleep(1)
                
        except Exception as e:
            logger.error(f"Ошибка в цикле: {e}")
            last_status = f"Ошибка: {str(e)[:30]}"
            time.sleep(60)
    
    loop.close()


def do_single_check():
    """Выполнить одну проверку VFS"""
    global last_status, selected_account
    
    account = VFS_ACCOUNTS[selected_account]
    driver = None
    
    try:
        logger.info(f"Проверка аккаунта: {account['email']}")
        
        options = uc.ChromeOptions()
        options.add_argument("--headless=new")
        options.add_argument("--disable-gpu")
        options.add_argument("--no-sandbox")
        options.add_argument("--lang=ru-RU")
        options.add_argument("--window-size=1920,1080")
        
        driver = uc.Chrome(options=options)
        driver.set_page_load_timeout(60)
        
        driver.get(VFS_CONFIG["login_url"])
        time.sleep(10)
        
        page_text = driver.find_element(By.TAG_NAME, 'body').text.lower()
        
        # Проверяем очередь
        if "очередь" in page_text or "queue" in page_text:
            logger.info("В очереди VFS...")
            time.sleep(120)  # Ждём 2 минуты
            page_text = driver.find_element(By.TAG_NAME, 'body').text.lower()
        
        # Проверяем ошибку 403
        if "403" in page_text or "page-not-found" in driver.current_url:
            driver.quit()
            return "⚠️ Ошибка 403 - смените IP"
        
        # Ищем форму входа
        try:
            email_input = driver.find_element(By.CSS_SELECTOR, 'input[formcontrolname="username"], input[type="email"], #email')
            password_input = driver.find_element(By.CSS_SELECTOR, 'input[type="password"], #password')
            
            # Закрываем cookies
            try:
                driver.find_element(By.ID, 'onetrust-accept-btn-handler').click()
                time.sleep(1)
            except:
                pass
            
            # Вводим данные
            email_input.clear()
            email_input.send_keys(account['email'])
            time.sleep(1)
            
            password_input.clear()
            password_input.send_keys(account['password'])
            time.sleep(7)
            
            # Нажимаем войти
            driver.execute_script('''
                const buttons = document.querySelectorAll('button');
                for (let btn of buttons) {
                    if (btn.textContent.toLowerCase().includes('войти') || 
                        btn.textContent.toLowerCase().includes('sign') ||
                        btn.type === 'submit') {
                        btn.click();
                        break;
                    }
                }
            ''')
            
            time.sleep(15)
            
            # Проверяем результат
            current_url = driver.current_url
            page_text = driver.find_element(By.TAG_NAME, 'body').text
            
            if "dashboard" in current_url:
                if "no slot" in page_text.lower() or "нет доступных" in page_text.lower():
                    driver.quit()
                    return "❌ Слоты недоступны"
                else:
                    driver.quit()
                    return "🎉 СЛОТ НАЙДЕН! Проверьте VFS Global!"
            elif "403" in page_text or "page-not-found" in current_url:
                driver.quit()
                return "⚠️ Ошибка 403"
            else:
                driver.quit()
                return f"⚠️ Не удалось войти"
                
        except NoSuchElementException:
            driver.quit()
            return "⚠️ Форма входа не найдена"
        
    except Exception as e:
        if driver:
            try:
                driver.quit()
            except:
                pass
        return f"❌ Ошибка: {str(e)[:50]}"


def main():
    """Запуск Telegram бота"""
    
    bot_token = TELEGRAM.get("bot_token", "")
    
    if not bot_token or "YOUR_" in bot_token:
        print("❌ Токен бота не настроен в config.py!")
        return
    
    print("=" * 50)
    print("  VFS Telegram Bot")
    print("=" * 50)
    print()
    print(f"Токен: {bot_token[:20]}...")
    print()
    
    # Создаём приложение
    app = Application.builder().token(bot_token).build()
    
    # Обработчик добавления аккаунта (conversation)
    conv_handler = ConversationHandler(
        entry_points=[CallbackQueryHandler(button_handler)],
        states={
            WAITING_EMAIL: [MessageHandler(filters.TEXT & ~filters.COMMAND, receive_email)],
            WAITING_PASSWORD: [MessageHandler(filters.TEXT & ~filters.COMMAND, receive_password)],
        },
        fallbacks=[CommandHandler("cancel", cancel), CommandHandler("start", start)],
    )
    
    # Добавляем обработчики
    app.add_handler(CommandHandler("start", start))
    app.add_handler(conv_handler)
    
    print("✅ Бот запущен!")
    print()
    print("Откройте бота в Telegram и отправьте /start")
    print()
    
    # Запускаем
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
