# -*- coding: utf-8 -*-
"""
VFS Global Bot - Простая версия с подключением к реальному Chrome
"""

import asyncio
import time
import logging
import sys
from playwright.async_api import async_playwright

from config import VFS_ACCOUNTS, VFS_CONFIG, TELEGRAM, CAPTCHA
from captcha_solver import get_captcha_solver
from telegram_notifier import create_notifier

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger(__name__)


async def run_vfs_check():
    """Основная функция проверки VFS"""
    
    # Используем второй аккаунт
    account = VFS_ACCOUNTS[1] if len(VFS_ACCOUNTS) > 1 else VFS_ACCOUNTS[0]
    logger.info(f"Используем аккаунт: {account['email']}")
    captcha_solver = get_captcha_solver(CAPTCHA)
    notifier = create_notifier(TELEGRAM)
    
    logger.info("=" * 50)
    logger.info("VFS Bot - Простая версия")
    logger.info("=" * 50)
    
    playwright = await async_playwright().start()
    
    try:
        # Подключаемся к уже запущенному браузеру (Chrome или Edge)
        logger.info("Подключение к браузеру (порт 9222)...")
        browser = await playwright.chromium.connect_over_cdp("http://127.0.0.1:9222")
        
        # Получаем контекст и страницу
        context = browser.contexts[0]
        if context.pages:
            page = context.pages[0]
        else:
            page = await context.new_page()
        
        logger.info("✅ Подключено к Chrome!")
        
        # Переходим на страницу входа VFS
        logger.info("Переход на VFS Global...")
        await page.goto(VFS_CONFIG["login_url"], wait_until="domcontentloaded", timeout=120000)
        
        # Ждём загрузки страницы
        logger.info("Ожидание загрузки (может занять время из-за очереди)...")
        
        # Ждём пока появится форма входа или очередь
        max_wait = 600  # 10 минут
        start_time = time.time()
        
        while time.time() - start_time < max_wait:
            try:
                page_text = await page.locator('body').inner_text()
                current_url = page.url
            except:
                await asyncio.sleep(3)
                continue
            
            # Проверяем очередь
            if "очередь" in page_text.lower() or "queue" in page_text.lower():
                logger.info("⏳ В очереди VFS... (пройдите Turnstile вручную если нужно)")
                await asyncio.sleep(10)
                continue
            
            # Проверяем ошибку 403
            if '"code"' in page_text and '403' in page_text:
                logger.info("⚠️ Ошибка 403, обновляем...")
                await page.reload()
                await asyncio.sleep(5)
                continue
            
            # Проверяем наличие формы входа
            email_field = page.locator('input[type="email"], input[formcontrolname="username"], input[name="email"]')
            if await email_field.count() > 0:
                logger.info("✅ Форма входа найдена!")
                break
            
            # Если страница пустая - ждём
            if len(page_text.strip()) < 100:
                await asyncio.sleep(3)
                continue
            
            await asyncio.sleep(3)
        
        # Вводим логин
        logger.info(f"Вводим email: {account['email']}")
        email_input = page.locator('input[type="email"], input[formcontrolname="username"], input[name="email"]').first
        await email_input.fill(account["email"])
        await asyncio.sleep(1)
        
        # Вводим пароль
        logger.info("Вводим пароль...")
        password_input = page.locator('input[type="password"]').first
        await password_input.fill(account["password"])
        await asyncio.sleep(1)
        
        # Ждём капчу если есть
        logger.info("Проверка капчи...")
        await asyncio.sleep(2)
        
        # Проверяем reCAPTCHA
        recaptcha = page.locator('iframe[src*="recaptcha"]')
        if await recaptcha.count() > 0:
            logger.info("🔐 Обнаружена reCAPTCHA!")
            site_key = await page.evaluate('''() => {
                const el = document.querySelector('[data-sitekey]');
                return el ? el.getAttribute('data-sitekey') : null;
            }''')
            
            if site_key:
                logger.info("Решаем через RuCaptcha...")
                try:
                    token = captcha_solver.solve_recaptcha_v2(site_key, page.url)
                    if token and token != "manual":
                        await page.evaluate(f'''() => {{
                            document.getElementById("g-recaptcha-response").innerHTML = "{token}";
                        }}''')
                        logger.info("✅ Капча решена!")
                except Exception as e:
                    logger.error(f"Ошибка решения капчи: {e}")
                    logger.info("⚠️ Решите капчу вручную в браузере!")
                    input("Нажмите Enter после решения капчи...")
        
        # Нажимаем кнопку входа
        logger.info("Нажимаем 'Войти'...")
        login_btn = page.locator('button[type="submit"], button:has-text("Sign In"), button:has-text("Войти")').first
        await login_btn.click()
        
        # Ждём результат
        logger.info("Ожидание авторизации...")
        await asyncio.sleep(5)
        
        # Проверяем успех
        current_url = page.url
        if "dashboard" in current_url or "appointment" in current_url:
            logger.info("✅ Авторизация успешна!")
            
            # Переходим к записи
            logger.info("Ищем кнопку записи...")
            book_btn = page.locator('button:has-text("Записаться"), button:has-text("Schedule"), button:has-text("Book"), a:has-text("Записаться")')
            if await book_btn.count() > 0:
                await book_btn.first.click()
                logger.info("Переход к записи...")
                await asyncio.sleep(5)
            
            # Проверяем слоты
            page_text = await page.locator('body').inner_text()
            
            if "no slot" in page_text.lower() or "нет доступных" in page_text.lower():
                logger.info("❌ Слоты недоступны")
            else:
                logger.info("🎉 Возможно есть слоты! Проверьте браузер!")
                notifier.notify_slot_found("Проверьте браузер!", account["name"])
        else:
            logger.warning(f"Неизвестный результат. URL: {current_url}")
        
        # Делаем скриншот
        await page.screenshot(path="result.png")
        logger.info("Скриншот сохранён: result.png")
        
        logger.info("=" * 50)
        logger.info("Проверка завершена!")
        logger.info("Браузер остаётся открытым для ручной проверки")
        logger.info("=" * 50)
        
    except Exception as e:
        logger.error(f"Ошибка: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        await playwright.stop()


if __name__ == "__main__":
    print()
    print("=" * 60)
    print("  VFS Bot - Простая версия")
    print("=" * 60)
    print()
    print("ИНСТРУКЦИЯ:")
    print("1. Сначала запустите start_chrome_debug.bat")
    print("2. В открывшемся Chrome вручную зайдите на visa.vfsglobal.com")
    print("3. Пройдите очередь и Turnstile ВРУЧНУЮ")
    print("4. Когда увидите форму входа - вернитесь сюда")
    print()
    input("Нажмите Enter когда будете готовы...")
    print()
    
    asyncio.run(run_vfs_check())









