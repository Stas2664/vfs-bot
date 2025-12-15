# -*- coding: utf-8 -*-
"""
VFS Global Bot - с реальными кликами мыши через pyautogui
Cloudflare не может отличить от человека!
"""

import asyncio
import time
import logging
import sys
import os
import pyautogui
from playwright.async_api import async_playwright

from config import VFS_ACCOUNTS, VFS_CONFIG, TELEGRAM, CAPTCHA
from telegram_notifier import create_notifier

# Отключаем failsafe pyautogui (движение в угол не остановит скрипт)
pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0.1

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger(__name__)


async def real_click(page, selector, description="элемент"):
    """Выполняет РЕАЛЬНЫЙ клик мышью через pyautogui"""
    try:
        element = page.locator(selector).first
        if await element.count() == 0:
            logger.warning(f"{description} не найден: {selector}")
            return False
        
        # Получаем координаты элемента на экране
        box = await element.bounding_box()
        if not box:
            logger.warning(f"Не удалось получить координаты {description}")
            return False
        
        # Вычисляем центр элемента
        # Нужно учесть позицию окна браузера
        x = box['x'] + box['width'] / 2
        y = box['y'] + box['height'] / 2
        
        # Получаем viewport offset (позиция браузера на экране)
        viewport = await page.evaluate('''() => {
            return {
                screenX: window.screenX || window.screenLeft || 0,
                screenY: window.screenY || window.screenTop || 0,
                outerHeight: window.outerHeight,
                innerHeight: window.innerHeight
            };
        }''')
        
        # Добавляем offset окна браузера + высоту панели инструментов
        toolbar_height = viewport['outerHeight'] - viewport['innerHeight']
        screen_x = viewport['screenX'] + x
        screen_y = viewport['screenY'] + toolbar_height + y
        
        logger.info(f"Реальный клик по {description}: ({int(screen_x)}, {int(screen_y)})")
        
        # Двигаем мышь плавно
        pyautogui.moveTo(screen_x, screen_y, duration=0.3)
        await asyncio.sleep(0.2)
        
        # Кликаем
        pyautogui.click()
        
        return True
        
    except Exception as e:
        logger.error(f"Ошибка реального клика: {e}")
        return False


async def real_click_turnstile(page):
    """Кликает по Turnstile чекбоксу реальным кликом"""
    logger.info("🔐 Ищем Turnstile для реального клика...")
    
    try:
        # Находим iframe Turnstile
        iframe = page.locator('iframe[src*="challenges.cloudflare.com"]').first
        
        if await iframe.count() == 0:
            logger.warning("Turnstile iframe не найден!")
            return False
        
        box = await iframe.bounding_box()
        if not box:
            logger.warning("Не удалось получить координаты Turnstile")
            return False
        
        # Чекбокс находится слева - кликаем на 25-30px от левого края
        x = box['x'] + 28
        y = box['y'] + box['height'] / 2
        
        # Получаем позицию окна
        viewport = await page.evaluate('''() => {
            return {
                screenX: window.screenX || window.screenLeft || 0,
                screenY: window.screenY || window.screenTop || 0,
                outerHeight: window.outerHeight,
                innerHeight: window.innerHeight
            };
        }''')
        
        toolbar_height = viewport['outerHeight'] - viewport['innerHeight']
        screen_x = viewport['screenX'] + x
        screen_y = viewport['screenY'] + toolbar_height + y
        
        logger.info(f"🖱️ Реальный клик по Turnstile: ({int(screen_x)}, {int(screen_y)})")
        
        # Плавное движение мыши как у человека
        pyautogui.moveTo(screen_x - 100, screen_y + 50, duration=0.2)
        await asyncio.sleep(0.1)
        pyautogui.moveTo(screen_x, screen_y, duration=0.3)
        await asyncio.sleep(0.2)
        
        # Клик
        pyautogui.click()
        logger.info("✅ Реальный клик выполнен!")
        
        return True
        
    except Exception as e:
        logger.error(f"Ошибка клика по Turnstile: {e}")
        return False


async def run_vfs_bot():
    """Главная функция бота"""
    
    account = VFS_ACCOUNTS[1] if len(VFS_ACCOUNTS) > 1 else VFS_ACCOUNTS[0]
    notifier = create_notifier(TELEGRAM)
    
    logger.info("=" * 50)
    logger.info("VFS Bot - Реальные клики мыши")
    logger.info(f"Аккаунт: {account['email']}")
    logger.info("НЕ ДВИГАЙТЕ МЫШЬ во время работы!")
    logger.info("=" * 50)
    
    await asyncio.sleep(3)
    
    playwright = await async_playwright().start()
    
    try:
        # Запускаем браузер НЕ в headless режиме
        browser = await playwright.chromium.launch(
            headless=False,
            args=[
                "--start-maximized",
                "--disable-blink-features=AutomationControlled",
            ]
        )
        
        context = await browser.new_context(
            viewport={"width": 1920, "height": 1080},
            locale="ru-RU",
            timezone_id="Europe/Moscow",
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        
        page = await context.new_page()
        
        # Скрываем автоматизацию
        await page.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
        """)
        
        logger.info("✅ Браузер запущен")
        
        # Загружаем VFS
        logger.info("Загрузка VFS Global...")
        await page.goto(VFS_CONFIG["login_url"], wait_until="domcontentloaded", timeout=120000)
        
        # Ждём загрузки
        await asyncio.sleep(5)
        
        # Главный цикл
        max_wait = 600
        start_time = time.time()
        
        while time.time() - start_time < max_wait:
            try:
                page_text = await page.locator('body').inner_text()
                current_url = page.url
            except:
                await asyncio.sleep(2)
                continue
            
            # Очередь
            if "очередь" in page_text.lower() or "queue" in page_text.lower():
                logger.info("⏳ В очереди VFS, ждём...")
                await asyncio.sleep(10)
                continue
            
            # Ошибка
            if "сеанс истёк" in page_text.lower() or "page-not-found" in current_url:
                logger.info("⚠️ Ошибка, обновляем...")
                await page.goto(VFS_CONFIG["login_url"])
                await asyncio.sleep(5)
                continue
            
            # Форма входа
            email_field = page.locator('input[type="email"], input[formcontrolname="username"]')
            password_field = page.locator('input[type="password"]')
            
            if await email_field.count() > 0 and await password_field.count() > 0:
                logger.info("✅ Форма входа найдена!")
                
                # Закрываем cookies через JavaScript
                try:
                    await page.evaluate('''() => {
                        // Удаляем overlay
                        const overlay = document.querySelector('.onetrust-pc-dark-filter');
                        if (overlay) overlay.remove();
                        
                        // Кликаем по кнопке принятия
                        const btn = document.querySelector('#onetrust-accept-btn-handler');
                        if (btn) btn.click();
                        
                        // Удаляем весь блок cookies
                        const sdk = document.querySelector('#onetrust-consent-sdk');
                        if (sdk) sdk.remove();
                    }''')
                    logger.info("Cookie popup удалён")
                    await asyncio.sleep(1)
                except:
                    pass
                
                # Вводим email через JavaScript
                email = account["email"]
                logger.info(f"Вводим email: {email}")
                await page.evaluate(f'''() => {{
                    const input = document.querySelector('input[formcontrolname="username"], input[type="email"], #email');
                    if (input) {{
                        input.value = "{email}";
                        input.dispatchEvent(new Event('input', {{bubbles: true}}));
                        input.dispatchEvent(new Event('change', {{bubbles: true}}));
                    }}
                }}''')
                
                await asyncio.sleep(1)
                
                # Вводим пароль через JavaScript
                password = account["password"]
                logger.info("Вводим пароль...")
                await page.evaluate(f'''() => {{
                    const input = document.querySelector('input[type="password"], #password');
                    if (input) {{
                        input.value = "{password}";
                        input.dispatchEvent(new Event('input', {{bubbles: true}}));
                        input.dispatchEvent(new Event('change', {{bubbles: true}}));
                    }}
                }}''')
                
                # Ждём 7 секунд
                logger.info("⏳ Ждём 7 секунд...")
                await asyncio.sleep(7)
                
                # РЕАЛЬНЫЙ клик по Turnstile
                clicked = await real_click_turnstile(page)
                
                if clicked:
                    # Ждём прохождения капчи
                    logger.info("⏳ Ждём прохождения Turnstile (15 сек)...")
                    await asyncio.sleep(15)
                
                # Проверяем активна ли кнопка
                login_btn = page.locator('button[type="submit"]').first
                
                for i in range(10):
                    is_disabled = await login_btn.is_disabled()
                    if not is_disabled:
                        logger.info("✅ Кнопка активна!")
                        break
                    logger.info(f"⏳ Кнопка неактивна... ({i+1}/10)")
                    await asyncio.sleep(2)
                
                # Нажимаем войти
                logger.info("Нажимаем 'Войти'...")
                await login_btn.click()
                
                logger.info("Ожидание авторизации...")
                await asyncio.sleep(10)
                
                # Проверяем результат
                if "dashboard" in page.url:
                    logger.info("🎉 АВТОРИЗАЦИЯ УСПЕШНА!")
                    break
                elif "login" in page.url:
                    logger.info("⚠️ Всё ещё на логине, пробуем снова...")
                    continue
                else:
                    logger.info(f"Результат: {page.url}")
                    break
            
            # Уже авторизованы
            if "dashboard" in current_url:
                logger.info("✅ Уже авторизованы!")
                break
            
            await asyncio.sleep(3)
        
        # Сохраняем скриншот
        await page.screenshot(path="vfs_result.png")
        logger.info("Скриншот: vfs_result.png")
        
        logger.info("=" * 50)
        logger.info("Готово! Браузер остаётся открытым.")
        logger.info("=" * 50)
        
        input("\nНажмите Enter для закрытия...")
        
    except Exception as e:
        logger.error(f"Ошибка: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        await browser.close()
        await playwright.stop()


if __name__ == "__main__":
    print("=" * 50)
    print("  VFS Bot - РЕАЛЬНЫЕ КЛИКИ МЫШИ")
    print("=" * 50)
    print()
    print("⚠️  НЕ ДВИГАЙТЕ МЫШЬ во время работы бота!")
    print("    Бот будет управлять мышью напрямую.")
    print()
    asyncio.run(run_vfs_bot())

