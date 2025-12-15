# -*- coding: utf-8 -*-
"""
VFS Global Bot - Полностью автоматическая версия
Сам проходит Turnstile и reCAPTCHA
"""

import asyncio
import time
import logging
import sys
import os
from playwright.async_api import async_playwright

from config import VFS_ACCOUNTS, VFS_CONFIG, TELEGRAM, CAPTCHA
from captcha_solver import get_captcha_solver
from telegram_notifier import create_notifier

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger(__name__)


async def solve_turnstile_once(page, captcha_solver):
    """Решает Turnstile ОДИН раз - кликом по чекбоксу"""
    try:
        # Ищем iframe Turnstile
        turnstile_iframe = page.frame_locator('iframe[src*="challenges.cloudflare.com"]')
        
        # Пробуем найти чекбокс внутри iframe
        checkbox = turnstile_iframe.locator('input[type="checkbox"], .mark, #challenge-stage')
        
        if await checkbox.count() > 0:
            logger.info("🔐 Кликаем по Turnstile чекбоксу...")
            await checkbox.first.click()
            await asyncio.sleep(2)
            return True
    except Exception as e:
        logger.debug(f"Turnstile клик: {e}")
    
    return False


async def solve_recaptcha(page, captcha_solver):
    """Автоматическое решение reCAPTCHA"""
    try:
        recaptcha = page.locator('iframe[src*="recaptcha"]')
        
        if await recaptcha.count() > 0:
            logger.info("🔐 Найдена reCAPTCHA, решаем через RuCaptcha...")
            
            site_key = await page.evaluate('''() => {
                const el = document.querySelector('[data-sitekey], .g-recaptcha');
                return el ? el.getAttribute('data-sitekey') : null;
            }''')
            
            if site_key:
                logger.info(f"Site key: {site_key[:20]}...")
                token = captcha_solver.solve_recaptcha_v2(site_key, page.url)
                
                if token and token != "manual":
                    await page.evaluate(f'''() => {{
                        const textarea = document.getElementById("g-recaptcha-response");
                        if (textarea) {{
                            textarea.innerHTML = "{token}";
                            textarea.value = "{token}";
                        }}
                        // Вызываем callback
                        if (typeof ___grecaptcha_cfg !== 'undefined') {{
                            Object.keys(___grecaptcha_cfg.clients || {{}}).forEach(key => {{
                                const client = ___grecaptcha_cfg.clients[key];
                                if (client) {{
                                    Object.keys(client).forEach(k => {{
                                        if (client[k] && client[k].callback) {{
                                            client[k].callback("{token}");
                                        }}
                                    }});
                                }}
                            }});
                        }}
                    }}''')
                    logger.info("✅ reCAPTCHA решена!")
                    return True
        
        return False
    except Exception as e:
        logger.warning(f"Ошибка reCAPTCHA: {e}")
        return False


async def wait_for_queue(page, captcha_solver):
    """Ждём пока очередь VFS пропустит"""
    logger.info("⏳ Находимся в очереди VFS...")
    
    # Пробуем кликнуть Turnstile ОДИН раз
    turnstile_clicked = False
    
    queue_start = time.time()
    max_queue_wait = 600  # 10 минут максимум на очередь
    
    while time.time() - queue_start < max_queue_wait:
        try:
            page_text = await page.locator('body').inner_text()
            
            # Проверяем что мы всё ещё в очереди
            if "очередь" not in page_text.lower() and "queue" not in page_text.lower():
                logger.info("✅ Очередь пройдена!")
                return True
            
            # Ищем время ожидания
            if "minute" in page_text.lower() or "минут" in page_text.lower():
                # Извлекаем время
                import re
                time_match = re.search(r'(\d+)\s*(minute|минут)', page_text.lower())
                if time_match:
                    wait_min = int(time_match.group(1))
                    logger.info(f"⏳ Время ожидания: ~{wait_min} минут")
            
            # Кликаем Turnstile только ОДИН раз
            if not turnstile_clicked:
                turnstile_clicked = await solve_turnstile_once(page, captcha_solver)
                if turnstile_clicked:
                    logger.info("✅ Turnstile кликнут, ждём очередь...")
            
            # Ждём - страница сама обновится
            await asyncio.sleep(10)
            
        except Exception as e:
            logger.debug(f"Ошибка в очереди: {e}")
            await asyncio.sleep(5)
    
    logger.warning("⚠️ Таймаут очереди")
    return False


async def run_vfs_bot():
    """Главная функция бота"""
    
    # Используем второй аккаунт
    account = VFS_ACCOUNTS[1] if len(VFS_ACCOUNTS) > 1 else VFS_ACCOUNTS[0]
    captcha_solver = get_captcha_solver(CAPTCHA)
    notifier = create_notifier(TELEGRAM)
    
    logger.info("=" * 50)
    logger.info("VFS Bot - Автоматическая версия v2")
    logger.info(f"Аккаунт: {account['email']}")
    logger.info("=" * 50)
    
    playwright = await async_playwright().start()
    
    # Путь для профиля браузера
    user_data_dir = os.path.join(os.path.dirname(__file__), "vfs_browser_data")
    os.makedirs(user_data_dir, exist_ok=True)
    
    try:
        # Запускаем браузер с persistent context
        logger.info("Запуск браузера...")
        context = await playwright.chromium.launch_persistent_context(
            user_data_dir,
            headless=False,
            slow_mo=100,
            viewport={"width": 1920, "height": 1080},
            locale="ru-RU",
            timezone_id="Europe/Moscow",
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            args=[
                "--disable-blink-features=AutomationControlled",
                "--disable-dev-shm-usage",
                "--no-sandbox",
            ]
        )
        
        page = context.pages[0] if context.pages else await context.new_page()
        
        # Скрываем признаки автоматизации
        await page.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
            window.chrome = {runtime: {}};
        """)
        
        logger.info("✅ Браузер запущен")
        
        # Переходим на VFS
        logger.info("Загрузка VFS Global...")
        await page.goto(VFS_CONFIG["login_url"], wait_until="domcontentloaded", timeout=120000)
        
        # Ждём загрузки
        await asyncio.sleep(5)
        
        # Закрываем cookie popup если есть
        try:
            cookie_btn = page.locator('button:has-text("Accept"), button:has-text("Принять"), button:has-text("OK"), #onetrust-accept-btn-handler, .onetrust-close-btn-handler')
            if await cookie_btn.count() > 0:
                logger.info("Закрываем cookie popup...")
                await cookie_btn.first.click()
                await asyncio.sleep(2)
        except:
            pass
        
        # Главный цикл
        max_wait = 600  # 10 минут на всё
        start_time = time.time()
        logged_in = False
        
        while time.time() - start_time < max_wait:
            try:
                page_text = await page.locator('body').inner_text()
                current_url = page.url
            except:
                await asyncio.sleep(2)
                continue
            
            # === ОЧЕРЕДЬ ===
            if "очередь" in page_text.lower() or "queue" in page_text.lower():
                queue_passed = await wait_for_queue(page, captcha_solver)
                if queue_passed:
                    await asyncio.sleep(3)
                    continue
                else:
                    logger.error("❌ Не удалось пройти очередь")
                    break
            
            # === ОШИБКА 403 ===
            if '"code"' in page_text and '403' in page_text:
                logger.info("⚠️ Ошибка 403, обновляем...")
                await page.reload()
                await asyncio.sleep(10)
                continue
            
            # === СТРАНИЦА ОШИБКИ ===
            if "page-not-found" in current_url or "сеанс истёк" in page_text.lower():
                logger.info("⚠️ Ошибка страницы, переходим на VFS...")
                await page.goto(VFS_CONFIG["login_url"], wait_until="domcontentloaded")
                await asyncio.sleep(5)
                continue
            
            # === ФОРМА ВХОДА ===
            email_field = page.locator('input[type="email"], input[formcontrolname="username"], input[placeholder*="email" i]')
            password_field = page.locator('input[type="password"]')
            
            if await email_field.count() > 0 and await password_field.count() > 0:
                logger.info("✅ Форма входа найдена!")
                
                # Закрываем cookie popup если есть
                try:
                    cookie_btn = page.locator('#onetrust-accept-btn-handler, button:has-text("Accept All"), .onetrust-close-btn-handler')
                    if await cookie_btn.count() > 0:
                        logger.info("Закрываем cookie popup...")
                        await cookie_btn.first.click(force=True)
                        await asyncio.sleep(2)
                except:
                    pass
                
                await solve_recaptcha(page, captcha_solver)
                await asyncio.sleep(1)
                
                # Вводим email через JavaScript (надёжнее)
                email = account["email"]
                logger.info(f"Вводим email: {email}")
                
                await page.evaluate(f'''() => {{
                    const emailInput = document.querySelector('input[type="email"], input[formcontrolname="username"]');
                    if (emailInput) {{
                        emailInput.focus();
                        emailInput.value = "{email}";
                        emailInput.dispatchEvent(new Event('input', {{ bubbles: true }}));
                        emailInput.dispatchEvent(new Event('change', {{ bubbles: true }}));
                    }}
                }}''')
                
                await asyncio.sleep(1)
                
                # Вводим пароль через JavaScript
                password = account["password"]
                logger.info("Вводим пароль...")
                
                await page.evaluate(f'''() => {{
                    const passInput = document.querySelector('input[type="password"]');
                    if (passInput) {{
                        passInput.focus();
                        passInput.value = "{password}";
                        passInput.dispatchEvent(new Event('input', {{ bubbles: true }}));
                        passInput.dispatchEvent(new Event('change', {{ bubbles: true }}));
                    }}
                }}''')
                
                # Ждём 5 секунд после ввода данных
                logger.info("⏳ Ждём 5 секунд...")
                await asyncio.sleep(5)
                
                # РЕШАЕМ TURNSTILE ЧЕРЕЗ RUCAPTCHA API
                logger.info("🔐 Решаем Turnstile через RuCaptcha API...")
                
                # Получаем sitekey
                site_key = await page.evaluate('''() => {
                    // Ищем sitekey в разных местах
                    const el = document.querySelector('.cf-turnstile[data-sitekey], [data-sitekey]');
                    if (el) return el.getAttribute('data-sitekey');
                    
                    // Ищем в iframe URL
                    const iframe = document.querySelector('iframe[src*="challenges.cloudflare.com"]');
                    if (iframe) {
                        const match = iframe.src.match(/sitekey=([^&]+)/);
                        if (match) return match[1];
                    }
                    return null;
                }''')
                
                if site_key:
                    logger.info(f"Sitekey найден: {site_key[:30]}...")
                    
                    try:
                        # Решаем через RuCaptcha
                        token = captcha_solver.solve_turnstile(site_key, page.url)
                        
                        if token:
                            logger.info("✅ Токен получен от RuCaptcha!")
                            
                            # Вставляем токен и вызываем callback
                            result = await page.evaluate(f'''(token) => {{
                                let success = false;
                                
                                // 1. Находим все скрытые поля для токена
                                const inputs = document.querySelectorAll('input[name="cf-turnstile-response"], textarea[name="cf-turnstile-response"]');
                                inputs.forEach(input => {{
                                    input.value = token;
                                }});
                                
                                // 2. Создаём поле если не существует
                                if (inputs.length === 0) {{
                                    const form = document.querySelector('form');
                                    if (form) {{
                                        const input = document.createElement('input');
                                        input.type = 'hidden';
                                        input.name = 'cf-turnstile-response';
                                        input.value = token;
                                        form.appendChild(input);
                                    }}
                                }}
                                
                                // 3. Ищем callback функцию в data-callback
                                const turnstileEl = document.querySelector('.cf-turnstile, [data-sitekey]');
                                if (turnstileEl) {{
                                    const callbackName = turnstileEl.getAttribute('data-callback');
                                    if (callbackName && typeof window[callbackName] === 'function') {{
                                        try {{
                                            window[callbackName](token);
                                            success = true;
                                        }} catch(e) {{}}
                                    }}
                                }}
                                
                                // 4. Пробуем стандартные Angular/VFS callbacks
                                const callbacks = ['onTurnstileSuccess', 'turnstileCallback', 'cfCallback', 'captchaCallback'];
                                for (const cb of callbacks) {{
                                    if (typeof window[cb] === 'function') {{
                                        try {{
                                            window[cb](token);
                                            success = true;
                                        }} catch(e) {{}}
                                    }}
                                }}
                                
                                // 5. Пробуем найти Angular компонент
                                try {{
                                    const ngComponent = document.querySelector('[formcontrolname="captcha"]');
                                    if (ngComponent) {{
                                        ngComponent.value = token;
                                        ngComponent.dispatchEvent(new Event('input', {{bubbles: true}}));
                                        ngComponent.dispatchEvent(new Event('change', {{bubbles: true}}));
                                        success = true;
                                    }}
                                }} catch(e) {{}}
                                
                                // 6. Триггерим события
                                document.dispatchEvent(new CustomEvent('cf-turnstile-callback', {{detail: {{token: token}}}}));
                                window.dispatchEvent(new CustomEvent('turnstileSuccess', {{detail: token}}));
                                
                                // 7. Проверяем кнопку
                                const btn = document.querySelector('button[type="submit"]');
                                if (btn) {{
                                    btn.disabled = false;
                                    btn.removeAttribute('disabled');
                                }}
                                
                                return success;
                            }}''', token)
                            
                            logger.info(f"✅ Токен вставлен! Callback: {result}")
                            await asyncio.sleep(3)
                        else:
                            logger.error("❌ Токен не получен!")
                    except Exception as e:
                        logger.error(f"Ошибка RuCaptcha: {e}")
                else:
                    logger.error("❌ Sitekey не найден!")
                
                await asyncio.sleep(3)
                
                # Проверяем что кнопка активна (Turnstile прошёл)
                login_btn = page.locator('button[type="submit"], button:has-text("Войти"), button:has-text("Sign In")').first
                
                # Ждём пока кнопка станет активной
                logger.info("Проверяем активность кнопки...")
                for i in range(15):  # До 15 секунд
                    try:
                        is_disabled = await login_btn.is_disabled()
                        if not is_disabled:
                            logger.info("✅ Кнопка активна!")
                            break
                        logger.info(f"⏳ Кнопка ещё неактивна... ({i+1}/15)")
                        await asyncio.sleep(1)
                    except:
                        await asyncio.sleep(1)
                
                # Нажимаем войти
                logger.info("Нажимаем 'Войти'...")
                await login_btn.click(force=True)
                
                logger.info("Ожидание авторизации...")
                await asyncio.sleep(10)
                
                # Проверяем результат
                new_url = page.url
                if "dashboard" in new_url or "appointment" in new_url:
                    logged_in = True
                    logger.info("✅ Авторизация успешна!")
                    break
                elif "login" in new_url:
                    # Всё ещё на странице логина - проверяем есть ли ошибка
                    page_text = await page.locator('body').inner_text()
                    if "incorrect" in page_text.lower() or "неверн" in page_text.lower() or "ошибк" in page_text.lower():
                        logger.error("❌ Неверный логин/пароль!")
                        break
                    else:
                        # Может Turnstile не прошёл - пробуем ещё раз
                        logger.info("⚠️ Всё ещё на странице логина, пробуем снова...")
                        continue
                else:
                    logged_in = True
                    break
            
            # === УЖЕ АВТОРИЗОВАНЫ ===
            if "dashboard" in current_url:
                logger.info("✅ Уже авторизованы!")
                logged_in = True
                break
            
            # Ждём и проверяем снова
            await asyncio.sleep(3)
        
        if logged_in:
            # Проверяем результат
            current_url = page.url
            page_text = await page.locator('body').inner_text()
            
            if "dashboard" in current_url or "appointment" in current_url:
                logger.info("🎉 Авторизация успешна!")
                
                # Ищем кнопку записи
                book_btn = page.locator('button:has-text("Записаться"), button:has-text("Schedule"), a:has-text("Book"), button:has-text("appointment")')
                if await book_btn.count() > 0:
                    logger.info("Переходим к записи...")
                    await book_btn.first.click()
                    await asyncio.sleep(5)
                
                # Проверяем слоты
                page_text = await page.locator('body').inner_text()
                if "no slot" in page_text.lower() or "нет доступных" in page_text.lower() or "not available" in page_text.lower():
                    logger.info("❌ Слоты недоступны")
                else:
                    logger.info("🎉 ВОЗМОЖНО ЕСТЬ СЛОТЫ! Проверьте браузер!")
                    notifier.notify_slot_found("Возможно есть слоты!", account["email"])
            else:
                logger.warning(f"Неизвестный результат. URL: {current_url}")
        
        # Сохраняем скриншот
        await page.screenshot(path="vfs_result.png")
        logger.info("Скриншот: vfs_result.png")
        
        logger.info("=" * 50)
        logger.info("Готово! Браузер остаётся открытым.")
        logger.info("=" * 50)
        
        # Ждём пока пользователь закроет
        input("\nНажмите Enter для закрытия...")
        
    except Exception as e:
        logger.error(f"Ошибка: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        await context.close()
        await playwright.stop()


if __name__ == "__main__":
    asyncio.run(run_vfs_bot())
