# -*- coding: utf-8 -*-
"""
VFS Global Bot - Мониторинг слотов для записи на болгарскую визу
"""

import asyncio
import random
import logging
import sys
import time
from datetime import datetime
from typing import Optional, Dict, Any, List
from playwright.async_api import async_playwright, Page, Browser, BrowserContext

# Stealth mode - пробуем импортировать, если не получится - работаем без него
try:
    from playwright_stealth import stealth_async
    STEALTH_AVAILABLE = True
except ImportError:
    STEALTH_AVAILABLE = False

from config import (
    VFS_ACCOUNTS, PROXIES, VFS_CONFIG, MONITORING, 
    TELEGRAM, CAPTCHA, BROWSER, LOGGING
)
from captcha_solver import get_captcha_solver, CaptchaSolverBase
from telegram_notifier import create_notifier, TelegramNotifier

# #region agent log - Debug logging
DEBUG_LOG_PATH = r"c:\Users\Admin\Desktop\Новая папка (2)\.cursor\debug.log"
import json
def debug_log(location: str, message: str, data: dict = None, hypothesis_id: str = ""):
    """Запись отладочного лога в файл NDJSON"""
    try:
        log_entry = {
            "timestamp": int(time.time() * 1000),
            "location": location,
            "message": message,
            "data": data or {},
            "sessionId": "vfs-debug",
            "hypothesisId": hypothesis_id
        }
        with open(DEBUG_LOG_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(log_entry, ensure_ascii=False) + "\n")
    except Exception as e:
        print(f"Debug log error: {e}")
# #endregion

# Настройка логирования
logging.basicConfig(
    level=getattr(logging, LOGGING.get("level", "INFO")),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOGGING.get("log_file", "vfs_bot.log"), encoding='utf-8'),
        logging.StreamHandler(sys.stdout) if LOGGING.get("console_output", True) else logging.NullHandler()
    ]
)
logger = logging.getLogger(__name__)


class VFSBot:
    """Бот для мониторинга слотов VFS Global"""
    
    def __init__(self):
        self.accounts = VFS_ACCOUNTS.copy()
        self.proxies = PROXIES.copy() if PROXIES else [None]
        self.current_account_idx = 0
        self.current_proxy_idx = 0
        self.retry_count = 0
        
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        
        self.captcha_solver: CaptchaSolverBase = get_captcha_solver(CAPTCHA)
        self.notifier: TelegramNotifier = create_notifier(TELEGRAM)
        
        self.running = False
        self.checks_count = 0
        self.slots_found_count = 0
    
    @property
    def current_account(self) -> Dict[str, str]:
        """Текущий аккаунт"""
        return self.accounts[self.current_account_idx]
    
    @property
    def current_proxy(self) -> Optional[Dict[str, str]]:
        """Текущий прокси"""
        if not self.proxies or self.proxies[0] is None:
            return None
        return self.proxies[self.current_proxy_idx]
    
    def rotate_account(self, reason: str = ""):
        """Переключиться на следующий аккаунт"""
        old_account = self.current_account["name"]
        self.current_account_idx = (self.current_account_idx + 1) % len(self.accounts)
        new_account = self.current_account["name"]
        
        logger.info(f"Смена аккаунта: {old_account} -> {new_account}. Причина: {reason}")
        
        if TELEGRAM.get("notify_on_account_switch"):
            self.notifier.notify_account_switch(old_account, new_account, reason)
        
        self.retry_count = 0
    
    def rotate_proxy(self):
        """Переключиться на следующий прокси"""
        if len(self.proxies) > 1:
            self.current_proxy_idx = (self.current_proxy_idx + 1) % len(self.proxies)
            logger.info(f"Смена прокси на индекс {self.current_proxy_idx}")
    
    async def human_delay(self, min_sec: float = None, max_sec: float = None):
        """Имитация человеческой задержки"""
        min_sec = min_sec or MONITORING["action_delay_min"]
        max_sec = max_sec or MONITORING["action_delay_max"]
        delay = random.uniform(min_sec, max_sec)
        await asyncio.sleep(delay)
    
    async def init_browser(self):
        """Инициализация браузера с persistent context"""
        logger.info("Инициализация браузера...")
        
        self.playwright = await async_playwright().start()
        
        browser_type = BROWSER.get("browser_type", "firefox")
        
        # Путь для сохранения профиля браузера
        import os
        user_data_dir = os.path.join(os.path.dirname(__file__), "browser_data", browser_type)
        os.makedirs(user_data_dir, exist_ok=True)
        
        # User agent
        user_agent = random.choice(BROWSER.get("user_agents", [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0"
        ]))
        
        # Настройки для persistent context
        context_options = {
            "user_agent": user_agent,
            "viewport": {"width": 1920, "height": 1080},
            "locale": "ru-RU",
            "timezone_id": "Europe/Moscow",
            "color_scheme": "light",
        }
        
        # Добавляем прокси если есть
        proxy = self.current_proxy
        if proxy:
            context_options["proxy"] = {
                "server": proxy["server"],
                "username": proxy.get("username"),
                "password": proxy.get("password"),
            }
            logger.info(f"Используется прокси: {proxy['server']}")
        
        # Используем persistent context (сохраняет cookies между сессиями)
        if browser_type == "firefox":
            self.context = await self.playwright.firefox.launch_persistent_context(
                user_data_dir,
                headless=BROWSER.get("headless", False),
                slow_mo=BROWSER.get("slow_mo", 50),
                **context_options
            )
            logger.info("Используется Firefox (persistent)")
        elif browser_type == "chromium":
            self.context = await self.playwright.chromium.launch_persistent_context(
                user_data_dir,
                headless=BROWSER.get("headless", False),
                slow_mo=BROWSER.get("slow_mo", 50),
                **context_options
            )
            logger.info("Используется Chromium (persistent)")
        else:
            self.context = await self.playwright.webkit.launch_persistent_context(
                user_data_dir,
                headless=BROWSER.get("headless", False),
                slow_mo=BROWSER.get("slow_mo", 50),
                **context_options
            )
            logger.info("Используется WebKit (persistent)")
        
        self.browser = None  # При persistent context browser не нужен отдельно
        
        # Получаем страницу
        if self.context.pages:
            self.page = self.context.pages[0]
        else:
            self.page = await self.context.new_page()
        
        self.page.set_default_timeout(MONITORING["page_timeout"] * 1000)
        
        # Stealth для Chromium
        if STEALTH_AVAILABLE and browser_type == "chromium":
            try:
                await stealth_async(self.page)
                logger.info("Браузер инициализирован (Chromium + stealth)")
            except Exception as e:
                logger.warning(f"Stealth: {e}")
        
        logger.info(f"Браузер инициализирован ({browser_type})")
    
    async def close_browser(self):
        """Закрытие браузера"""
        try:
            if self.context:
                await self.context.close()
            if self.browser:
                await self.browser.close()
            if hasattr(self, 'playwright') and self.playwright:
                await self.playwright.stop()
        except:
            pass
        finally:
            self.browser = None
            self.context = None
            self.page = None
            logger.info("Браузер закрыт")
    
    async def login(self) -> bool:
        """
        Авторизация на сайте VFS Global
        
        Returns:
            True если успешно, False при ошибке
        """
        account = self.current_account
        logger.info(f"Попытка входа под аккаунтом: {account['name']} ({account['email']})")
        
        try:
            # #region agent log - H1: Page load
            debug_log("vfs_bot.py:login:start", "Starting login process", {"email": account['email']}, "H1")
            # #endregion
            
            # Переходим на страницу входа и ждём прохождения очереди Cloudflare
            logger.info("Загрузка страницы входа VFS...")
            await self.page.goto(VFS_CONFIG["login_url"], wait_until="domcontentloaded", timeout=120000)
            
            # Ждем пока исчезнет спиннер загрузки и появится форма
            logger.info("Ожидание загрузки страницы...")
            
            # Обработка виртуальной очереди VFS и других проверок
            queue_wait_start = time.time()
            max_queue_wait = MONITORING.get("queue_timeout", 600)  # По умолчанию 10 минут
            
            import re
            last_log_time = 0
            
            while time.time() - queue_wait_start < max_queue_wait:
                try:
                    page_text = await self.page.locator('body').inner_text()
                except:
                    page_text = ""
                
                current_url = self.page.url
                current_time = time.time()
                
                # 0. Проверка на JSON ошибку 403 (Cloudflare блокировка)
                if '"code"' in page_text and '403' in page_text:
                    if current_time - last_log_time > 10:
                        logger.info("⚠️ Ошибка 403 - ждём прохождения Cloudflare...")
                        last_log_time = current_time
                    # Обновляем страницу и ждём
                    await self.page.reload()
                    await asyncio.sleep(5)
                    continue
                
                # 0.1 Проверка на страницу ошибки "Сеанс истёк"
                error_keywords = ["сеанс истёк", "недействителен", "session expired"]
                is_error_page = any(kw in page_text.lower() for kw in error_keywords) or "page-not-found" in current_url
                
                if is_error_page:
                    logger.info("⚠️ Страница ошибки. Обновляем...")
                    await self.page.reload()
                    await asyncio.sleep(5)
                    continue
                
                # 1. Проверка на виртуальную очередь VFS (приоритет!)
                # Более точное определение - должны быть специфичные слова очереди
                queue_keywords = ["находитесь в очереди", "you are in queue", "virtual queue", "виртуальную очередь"]
                is_queue = any(kw in page_text.lower() for kw in queue_keywords)
                
                if is_queue:
                    # Логируем не чаще раза в 30 секунд
                    if current_time - last_log_time > 30:
                        time_match = re.search(r'(\d+)\s*(minute|минут|second|секунд|min)', page_text.lower())
                        if time_match:
                            wait_info = f"{time_match.group(1)} {time_match.group(2)}"
                        else:
                            wait_info = "ожидаем..."
                        logger.info(f"⏳ Очередь VFS: {wait_info}")
                        last_log_time = current_time
                    
                    # Проверяем на Cloudflare Turnstile и кликаем по нему
                    turnstile_clicked = False
                    
                    # Метод 1: Ищем iframe Turnstile и кликаем внутри
                    try:
                        iframes = await self.page.locator('iframe').all()
                        for iframe in iframes:
                            src = await iframe.get_attribute('src') or ''
                            if 'challenge' in src or 'turnstile' in src:
                                logger.info("🔐 Найден Turnstile iframe, кликаем...")
                                # Кликаем по центру iframe
                                await iframe.click()
                                turnstile_clicked = True
                                await asyncio.sleep(3)
                                break
                    except Exception as e:
                        pass
                    
                    # Метод 2: Ищем div с Turnstile
                    if not turnstile_clicked:
                        try:
                            turnstile_div = self.page.locator('.cf-turnstile, [data-sitekey], div[id*="turnstile"]')
                            if await turnstile_div.count() > 0:
                                logger.info("🔐 Найден Turnstile div, кликаем...")
                                await turnstile_div.first.click()
                                turnstile_clicked = True
                                await asyncio.sleep(3)
                        except:
                            pass
                    
                    # Метод 3: Ищем чекбокс с текстом про человека
                    if not turnstile_clicked:
                        try:
                            human_check = self.page.locator('text=человек, text=Подтвердите, text=verify, text=human')
                            if await human_check.count() > 0:
                                logger.info("🔐 Найден чекбокс верификации, кликаем...")
                                await human_check.first.click()
                                turnstile_clicked = True
                                await asyncio.sleep(3)
                        except:
                            pass
                    
                    # Если Turnstile кликнули - продолжаем ждать
                    if turnstile_clicked:
                        continue
                    
                    # Если ничего не нашли - пробуем решить через API
                    try:
                        turnstile_div = self.page.locator('.cf-turnstile, [data-sitekey]')
                        if await turnstile_div.count() > 0:
                            site_key = await turnstile_div.first.get_attribute('data-sitekey')
                            if site_key and hasattr(self.captcha_solver, 'solve_turnstile'):
                                logger.info("🔐 Решаем Turnstile через RuCaptcha API...")
                                try:
                                    token = self.captcha_solver.solve_turnstile(site_key, self.page.url)
                                    if token:
                                        await self.page.evaluate(f'''() => {{
                                            const input = document.querySelector('[name="cf-turnstile-response"], input[name*="turnstile"]');
                                            if (input) input.value = "{token}";
                                            if (window.turnstile) window.turnstile.getResponse = () => "{token}";
                                        }}''')
                                        logger.info("✅ Turnstile токен вставлен!")
                                        await asyncio.sleep(3)
                                        # Обновляем страницу чтобы применить токен
                                        await self.page.reload()
                                        continue
                                except Exception as e:
                                    logger.warning(f"API решение не удалось: {e}")
                    except:
                        pass
                    
                    await asyncio.sleep(5)
                    continue
                
                # 2. Проверка на реальный Cloudflare (конкретные элементы)
                try:
                    cf_challenge = self.page.locator('#challenge-running, #challenge-stage, .cf-browser-verification, #cf-content')
                    if await cf_challenge.count() > 0:
                        if current_time - last_log_time > 10:
                            logger.info("☁️ Cloudflare проверка, ожидание...")
                            last_log_time = current_time
                        await asyncio.sleep(2)
                        continue
                except:
                    pass
                
                # 3. Проверка на спиннер/загрузку
                try:
                    # Если страница почти пустая - ещё грузится
                    if len(page_text.strip()) < 100:
                        await asyncio.sleep(2)
                        continue
                except:
                    pass
                
                # 4. Если нашли форму входа - выходим из цикла
                try:
                    login_form = self.page.locator('input[type="email"], input[type="password"], input[formcontrolname="username"]')
                    if await login_form.count() > 0:
                        logger.info("✅ Форма входа найдена!")
                        break
                except:
                    pass
                
                # 5. Проверяем URL - если мы уже на странице логина
                current_url = self.page.url
                if "/login" in current_url and len(page_text) > 200:
                    # Страница загружена, но форма не найдена стандартными селекторами
                    # Пробуем найти любые input
                    any_input = self.page.locator('input')
                    if await any_input.count() > 0:
                        logger.info("✅ Страница входа загружена")
                        break
                
                await asyncio.sleep(3)
            
            # Финальное ожидание появления формы входа
            try:
                await self.page.wait_for_selector('input[type="email"], input[type="text"], input[formcontrolname="username"], #email, input[type="password"]', timeout=30000)
                logger.info("Форма входа загружена!")
            except Exception as e:
                logger.warning(f"Форма не найдена: {e}")
                # Делаем скриншот для отладки
                await self.page.screenshot(path="debug_login_page.png")
                logger.info("Скриншот сохранён: debug_login_page.png")
            
            await self.human_delay(2, 4)
            
            # #region agent log - H1: Page loaded
            current_url = self.page.url
            page_title = await self.page.title()
            debug_log("vfs_bot.py:login:page_loaded", "Login page loaded", {"url": current_url, "title": page_title}, "H1")
            # #endregion
            
            # Ждем загрузки формы
            # #region agent log - H1: Find input fields
            input_fields = await self.page.locator('input').all()
            input_info = []
            for inp in input_fields[:10]:  # First 10 inputs
                try:
                    attrs = await inp.evaluate('el => ({type: el.type, name: el.name, id: el.id, placeholder: el.placeholder, formcontrolname: el.getAttribute("formcontrolname")})')
                    input_info.append(attrs)
                except: pass
            debug_log("vfs_bot.py:login:inputs_found", "Found input fields on page", {"inputs": input_info, "count": len(input_fields)}, "H1")
            logger.info(f"Найдено полей ввода: {len(input_fields)}")
            # #endregion
            
            # Ждём чтобы Angular/React успел отрендерить форму
            await asyncio.sleep(3)
            
            # Пробуем разные селекторы для поля email
            email_selectors = [
                'input[formcontrolname="username"]',
                'input[formcontrolname="email"]',
                'input#username',
                'input#email',
                'input[type="email"]',
                'input[name="email"]',
                'input[name="username"]',
                'input[placeholder*="email" i]',
                'input[placeholder*="Email"]',
                'input[placeholder*="почт" i]',
                'input[placeholder*="Электронн" i]',
                'input[placeholder*="логин" i]',
                'input[placeholder*="login" i]',
                '.mat-input-element',
                'mat-form-field input',
                '.form-control[type="text"]',
                '.form-control[type="email"]',
                'input.ng-untouched',
                'input[aria-label*="email" i]',
                'input[aria-label*="user" i]',
            ]
            
            email_input = None
            email_selector = None
            
            # Сначала логируем все найденные input для отладки
            all_inputs = await self.page.locator('input').all()
            logger.info(f"Всего input элементов на странице: {len(all_inputs)}")
            for i, inp in enumerate(all_inputs[:5]):
                try:
                    inp_type = await inp.get_attribute('type') or 'text'
                    inp_name = await inp.get_attribute('name') or ''
                    inp_id = await inp.get_attribute('id') or ''
                    inp_placeholder = await inp.get_attribute('placeholder') or ''
                    inp_formcontrol = await inp.get_attribute('formcontrolname') or ''
                    logger.info(f"  Input {i}: type={inp_type}, name={inp_name}, id={inp_id}, placeholder={inp_placeholder}, formcontrol={inp_formcontrol}")
                except:
                    pass
            
            for selector in email_selectors:
                try:
                    locator = self.page.locator(selector).first
                    if await locator.count() > 0:
                        if await locator.is_visible():
                            email_input = locator
                            email_selector = selector
                            logger.info(f"✅ Найдено поле email: {selector}")
                            break
                except:
                    continue
            
            if not email_input:
                # Если не нашли - берем первый видимый текстовый input
                all_visible = self.page.locator('input:visible')
                count = await all_visible.count()
                logger.info(f"Видимых input: {count}")
                
                for i in range(count):
                    inp = all_visible.nth(i)
                    inp_type = await inp.get_attribute('type') or 'text'
                    if inp_type in ['text', 'email', '']:
                        email_input = inp
                        email_selector = f"visible input #{i} (type={inp_type})"
                        logger.info(f"Используем: {email_selector}")
                        break
                
                if not email_input:
                    # Делаем ещё один скриншот
                    await self.page.screenshot(path="debug_no_email_field.png")
                    logger.error("Скриншот сохранён: debug_no_email_field.png")
                    raise Exception("Не найдено поле для ввода email!")
            
            # #region agent log - H1: Email selector found
            debug_log("vfs_bot.py:login:email_selector", "Email selector found", {"selector": email_selector}, "H1")
            # #endregion
            
            # Вводим email
            await email_input.click()
            await self.human_delay(0.3, 0.6)
            await email_input.fill("")
            await self.human_delay(0.5, 1.0)
            await email_input.type(account["email"], delay=random.randint(50, 150))
            logger.info(f"Email введен: {account['email']}")
            
            # #region agent log - H1: Email entered
            debug_log("vfs_bot.py:login:email_entered", "Email entered successfully", {"selector": email_selector}, "H1")
            # #endregion
            
            await self.human_delay()
            
            # Вводим пароль
            password_selectors = [
                'input[formcontrolname="password"]',
                'input[type="password"]',
                'input#password',
                'input[name="password"]',
            ]
            
            password_input = None
            for selector in password_selectors:
                try:
                    locator = self.page.locator(selector).first
                    if await locator.count() > 0 and await locator.is_visible():
                        password_input = locator
                        logger.info(f"Найдено поле пароля: {selector}")
                        break
                except:
                    continue
            
            if not password_input:
                password_input = self.page.locator('input[type="password"]').first
            
            await password_input.click()
            await self.human_delay(0.3, 0.5)
            await password_input.fill("")
            await self.human_delay(0.5, 1.0)
            await password_input.type(account["password"], delay=random.randint(50, 150))
            logger.info("Пароль введен")
            
            # #region agent log - H1: Password entered
            debug_log("vfs_bot.py:login:password_entered", "Password entered", {}, "H1")
            # #endregion
            
            await self.human_delay()
            
            # Обработка капчи
            await self._handle_captcha()
            
            # #region agent log - H2: After captcha
            debug_log("vfs_bot.py:login:after_captcha", "Captcha handling completed", {}, "H2")
            # #endregion
            
            await self.human_delay()
            
            # #region agent log - H1: Find login button
            buttons = await self.page.locator('button').all()
            button_info = []
            for btn in buttons[:10]:
                try:
                    attrs = await btn.evaluate('el => ({type: el.type, text: el.innerText, class: el.className})')
                    button_info.append(attrs)
                except: pass
            debug_log("vfs_bot.py:login:buttons_found", "Found buttons on page", {"buttons": button_info}, "H1")
            # #endregion
            
            # Нажимаем кнопку входа
            login_button = self.page.locator('button[type="submit"], button:has-text("Sign In"), button:has-text("Login"), button:has-text("Войти")').first
            await login_button.click()
            
            logger.info("Кнопка входа нажата, ожидание...")
            
            # #region agent log - H3: After login click
            debug_log("vfs_bot.py:login:button_clicked", "Login button clicked, waiting for redirect", {}, "H3")
            # #endregion
            
            # Ждем перехода на dashboard или ошибки
            try:
                # Ждем либо dashboard, либо ошибку
                await self.page.wait_for_url("**/dashboard**", timeout=30000)
                # #region agent log - H3: Login success
                debug_log("vfs_bot.py:login:success", "Login successful - redirected to dashboard", {"url": self.page.url}, "H3")
                # #endregion
                logger.info("Авторизация успешна! Перешли на dashboard.")
                return True
                
            except Exception as wait_err:
                # #region agent log - H3: Dashboard wait failed
                current_url = self.page.url
                page_text = await self.page.locator('body').inner_text()
                debug_log("vfs_bot.py:login:wait_failed", "Dashboard wait failed", {"url": current_url, "error": str(wait_err), "body_preview": page_text[:500]}, "H3")
                # #endregion
                
                # Проверяем на ошибки
                error_element = self.page.locator('.alert-danger, .error-message, .toast-error, [class*="error"], [class*="alert"]')
                if await error_element.count() > 0:
                    error_text = await error_element.first.text_content()
                    # #region agent log - H3: Error found
                    debug_log("vfs_bot.py:login:error_found", "Error element found", {"error_text": error_text}, "H3")
                    # #endregion
                    logger.error(f"Ошибка авторизации: {error_text}")
                    return False
                
                # Проверяем URL
                if "dashboard" in current_url or "appointment" in current_url or "book" in current_url:
                    # #region agent log - H3: URL check success
                    debug_log("vfs_bot.py:login:url_success", "Login successful (URL check)", {"url": current_url}, "H3")
                    # #endregion
                    logger.info("Авторизация успешна (по URL)!")
                    return True
                
                logger.warning(f"Непонятный результат авторизации. URL: {current_url}")
                return False
                
        except Exception as e:
            logger.error(f"Ошибка при авторизации: {e}")
            return False
    
    async def _handle_captcha(self):
        """Обработка капчи на странице - автоматическое решение через API"""
        logger.info("Проверка наличия капчи...")
        
        try:
            # #region agent log - H2: Captcha detection
            iframes = await self.page.locator('iframe').all()
            iframe_info = []
            for iframe in iframes[:10]:
                try:
                    src = await iframe.get_attribute('src')
                    iframe_info.append({"src": src})
                except: pass
            
            # Check for various captcha elements
            captcha_elements = {
                "recaptcha_iframe": await self.page.locator('iframe[src*="recaptcha"]').count(),
                "g_recaptcha_div": await self.page.locator('.g-recaptcha').count(),
                "hcaptcha": await self.page.locator('[data-hcaptcha], iframe[src*="hcaptcha"]').count(),
                "captcha_image": await self.page.locator('img[src*="captcha"], [class*="captcha"] img').count(),
            }
            debug_log("vfs_bot.py:captcha:detection", "Captcha detection results", {"iframes": iframe_info, "captcha_elements": captcha_elements}, "H2")
            # #endregion
            
            page_url = self.page.url
            
            # 1. Проверяем reCAPTCHA v2
            recaptcha_frame = self.page.locator('iframe[src*="recaptcha"]')
            if await recaptcha_frame.count() > 0:
                logger.info("Обнаружена reCAPTCHA v2")
                # #region agent log - H2: reCAPTCHA found
                debug_log("vfs_bot.py:captcha:recaptcha_found", "reCAPTCHA v2 detected", {}, "H2")
                # #endregion
                
                site_key = await self._get_recaptcha_sitekey()
                if site_key:
                    logger.info(f"Site key: {site_key[:20]}...")
                    try:
                        # Решаем через API
                        token = self.captcha_solver.solve_recaptcha_v2(site_key, page_url)
                        if token and token != "manual":
                            await self._inject_recaptcha_token(token)
                            logger.info("✅ reCAPTCHA решена автоматически!")
                            return
                    except Exception as e:
                        logger.warning(f"Ошибка автоматического решения: {e}")
                
                # Fallback на ручное решение
                logger.info("⏳ Ожидание ручного решения капчи...")
                input("Решите капчу в браузере и нажмите Enter...")
                return
            
            # 2. Проверяем hCaptcha
            hcaptcha = self.page.locator('[data-hcaptcha-widget-id], iframe[src*="hcaptcha"]')
            if await hcaptcha.count() > 0:
                logger.info("Обнаружена hCaptcha")
                site_key = await self._get_hcaptcha_sitekey()
                if site_key and hasattr(self.captcha_solver, 'solve_hcaptcha'):
                    try:
                        token = self.captcha_solver.solve_hcaptcha(site_key, page_url)
                        if token:
                            await self._inject_hcaptcha_token(token)
                            logger.info("✅ hCaptcha решена автоматически!")
                            return
                    except Exception as e:
                        logger.warning(f"Ошибка решения hCaptcha: {e}")
                
                logger.info("⏳ Ожидание ручного решения hCaptcha...")
                input("Решите капчу в браузере и нажмите Enter...")
                return
            
            # 3. Проверяем reCAPTCHA v3 (invisible)
            recaptcha_v3 = self.page.locator('[data-sitekey][data-size="invisible"], script[src*="recaptcha"][src*="v3"]')
            if await recaptcha_v3.count() > 0:
                logger.info("Обнаружена reCAPTCHA v3 (invisible)")
                site_key = await self._get_recaptcha_sitekey()
                if site_key and hasattr(self.captcha_solver, 'solve_recaptcha_v3'):
                    try:
                        token = self.captcha_solver.solve_recaptcha_v3(site_key, page_url)
                        if token:
                            await self._inject_recaptcha_token(token)
                            logger.info("✅ reCAPTCHA v3 решена!")
                            return
                    except Exception as e:
                        logger.warning(f"Ошибка решения reCAPTCHA v3: {e}")
            
            logger.info("Капча не обнаружена или уже пройдена")
                
        except Exception as e:
            logger.warning(f"Ошибка обработки капчи: {e}")
            debug_log("vfs_bot.py:captcha:error", "Captcha handling error", {"error": str(e)}, "H2")
            logger.info("⏳ Если есть капча - решите её вручную...")
            input("Нажмите Enter после решения капчи (или если её нет)...")
    
    async def _inject_recaptcha_token(self, token: str):
        """Вставка токена reCAPTCHA в страницу"""
        await self.page.evaluate(f'''() => {{
            // Находим все поля для токена
            const responseFields = document.querySelectorAll('[name="g-recaptcha-response"], #g-recaptcha-response, .g-recaptcha-response');
            responseFields.forEach(field => {{
                field.innerHTML = "{token}";
                field.value = "{token}";
            }});
            
            // Пробуем вызвать callback если есть
            if (typeof ___grecaptcha_cfg !== 'undefined') {{
                Object.keys(___grecaptcha_cfg.clients).forEach(key => {{
                    const client = ___grecaptcha_cfg.clients[key];
                    if (client && client.W && client.W.W) {{
                        client.W.W.callback("{token}");
                    }}
                }});
            }}
            
            // Альтернативный способ через window callback
            if (window.captchaCallback) {{
                window.captchaCallback("{token}");
            }}
        }}''')
        await self.human_delay(0.5, 1)
    
    async def _inject_hcaptcha_token(self, token: str):
        """Вставка токена hCaptcha в страницу"""
        await self.page.evaluate(f'''() => {{
            const responseFields = document.querySelectorAll('[name="h-captcha-response"], [name="g-recaptcha-response"]');
            responseFields.forEach(field => {{
                field.innerHTML = "{token}";
                field.value = "{token}";
            }});
        }}''')
        await self.human_delay(0.5, 1)
    
    async def _get_hcaptcha_sitekey(self) -> Optional[str]:
        """Получить site key hCaptcha"""
        try:
            sitekey = await self.page.evaluate('''() => {
                const el = document.querySelector('[data-sitekey], .h-captcha');
                return el ? el.getAttribute('data-sitekey') : null;
            }''')
            return sitekey
        except Exception:
            return None
    
    async def _get_recaptcha_sitekey(self) -> Optional[str]:
        """Получить site key reCAPTCHA"""
        try:
            # Ищем в div с классом g-recaptcha
            sitekey = await self.page.evaluate('''
                () => {
                    const el = document.querySelector('.g-recaptcha, [data-sitekey]');
                    return el ? el.getAttribute('data-sitekey') : null;
                }
            ''')
            return sitekey
        except Exception:
            return None
    
    async def navigate_to_booking(self) -> bool:
        """
        Перейти на страницу записи на прием
        
        Returns:
            True если успешно
        """
        logger.info("Переход к записи на прием...")
        
        try:
            await self.human_delay()
            
            # #region agent log - H4: Dashboard analysis
            current_url = self.page.url
            page_text = await self.page.locator('body').inner_text()
            links = await self.page.locator('a').all()
            link_info = []
            for link in links[:20]:
                try:
                    href = await link.get_attribute('href')
                    text = await link.inner_text()
                    link_info.append({"href": href, "text": text[:50] if text else ""})
                except: pass
            
            buttons_on_page = await self.page.locator('button').all()
            btn_texts = []
            for btn in buttons_on_page[:15]:
                try:
                    text = await btn.inner_text()
                    btn_texts.append(text[:50] if text else "")
                except: pass
            
            debug_log("vfs_bot.py:booking:dashboard", "Dashboard page analysis", {"url": current_url, "links": link_info, "buttons": btn_texts, "body_preview": page_text[:800]}, "H4")
            # #endregion
            
            # Ищем кнопку "Записаться на прием" / "Schedule Appointment" / "New Booking"
            booking_button = self.page.locator(
                'button:has-text("Записаться"), '
                'button:has-text("записаться"), '
                'button:has-text("Schedule"), '
                'button:has-text("New Booking"), '
                'button:has-text("Book"), '
                'button:has-text("прием"), '
                'a:has-text("Записаться"), '
                'a:has-text("Schedule"), '
                'a:has-text("New Booking"), '
                'a:has-text("Book"), '
                '.appointment-btn, '
                '[data-testid="schedule-appointment"]'
            )
            
            if await booking_button.count() > 0:
                # #region agent log - H4: Booking button found
                debug_log("vfs_bot.py:booking:button_found", "Booking button found", {"count": await booking_button.count()}, "H4")
                # #endregion
                await booking_button.first.click()
                logger.info("Нажата кнопка записи на прием")
                await self.human_delay(2, 4)
                
                # #region agent log - H4: After booking click
                new_url = self.page.url
                debug_log("vfs_bot.py:booking:after_click", "After booking button click", {"url": new_url}, "H4")
                # #endregion
                return True
            else:
                # #region agent log - H4: No button, try direct URL
                debug_log("vfs_bot.py:booking:no_button", "No booking button found, trying direct URL", {}, "H4")
                # #endregion
                # Пробуем найти по ссылке
                await self.page.goto(f"{VFS_CONFIG['base_url']}/book-appointment", wait_until="networkidle")
                await self.human_delay()
                return True
                
        except Exception as e:
            # #region agent log - H4: Error
            debug_log("vfs_bot.py:booking:error", "Error navigating to booking", {"error": str(e)}, "H4")
            # #endregion
            logger.error(f"Ошибка перехода к записи: {e}")
            return False
    
    async def select_appointment_options(self) -> bool:
        """
        Выбор параметров записи: Москва, Short Stay, Submission of documents
        
        Returns:
            True если успешно
        """
        logger.info("Выбор параметров записи...")
        
        try:
            await self.human_delay()
            
            # #region agent log - H4: Options page analysis
            current_url = self.page.url
            page_text = await self.page.locator('body').inner_text()
            
            # Find all select/dropdown elements
            selects = await self.page.locator('select, mat-select, [role="listbox"], [role="combobox"]').all()
            select_info = []
            for sel in selects[:10]:
                try:
                    tag = await sel.evaluate('el => el.tagName')
                    attrs = await sel.evaluate('el => ({id: el.id, name: el.name, class: el.className, formcontrolname: el.getAttribute("formcontrolname")})')
                    select_info.append({"tag": tag, **attrs})
                except: pass
            
            debug_log("vfs_bot.py:options:page_analysis", "Options page analysis", {"url": current_url, "selects": select_info, "body_preview": page_text[:1000]}, "H4")
            # #endregion
            
            # 1. Выбираем центр подачи - Москва
            logger.info("Выбор центра: Moscow...")
            center_select = self.page.locator(
                'mat-select[formcontrolname="Center"], '
                'select[formcontrolname="Center"], '
                '#mat-select-0, '
                '[data-placeholder*="центр"], '
                '[aria-label*="Center"], '
                'mat-select:first-of-type'
            )
            
            if await center_select.count() > 0:
                await center_select.first.click()
                await self.human_delay(0.5, 1)
                
                # Выбираем Moscow
                moscow_option = self.page.locator(
                    'mat-option:has-text("Moscow"), '
                    'mat-option:has-text("Москва"), '
                    'option:has-text("Moscow"), '
                    'option:has-text("Москва")'
                )
                if await moscow_option.count() > 0:
                    await moscow_option.first.click()
                    logger.info("Выбран центр: Moscow")
                    await self.human_delay()
            
            # 2. Выбираем категорию визы - Short Stay
            logger.info("Выбор категории: Short Stay...")
            category_select = self.page.locator(
                'mat-select[formcontrolname="VisaCategory"], '
                'mat-select[formcontrolname="Category"], '
                'select[formcontrolname="VisaCategory"], '
                '#mat-select-1, '
                '[aria-label*="Category"], '
                'mat-select:nth-of-type(2)'
            )
            
            if await category_select.count() > 0:
                await category_select.first.click()
                await self.human_delay(0.5, 1)
                
                short_stay_option = self.page.locator(
                    'mat-option:has-text("Short Stay"), '
                    'mat-option:has-text("Short stay"), '
                    'mat-option:has-text("Краткосрочная"), '
                    'option:has-text("Short Stay")'
                )
                if await short_stay_option.count() > 0:
                    await short_stay_option.first.click()
                    logger.info("Выбрана категория: Short Stay")
                    await self.human_delay()
            
            # 3. Выбираем подкатегорию - Submission of documents
            logger.info("Выбор подкатегории: Submission of documents...")
            subcategory_select = self.page.locator(
                'mat-select[formcontrolname="SubCategory"], '
                'mat-select[formcontrolname="VisaSubCategory"], '
                'select[formcontrolname="SubCategory"], '
                '#mat-select-2, '
                '[aria-label*="Sub"], '
                'mat-select:nth-of-type(3)'
            )
            
            if await subcategory_select.count() > 0:
                await subcategory_select.first.click()
                await self.human_delay(0.5, 1)
                
                submission_option = self.page.locator(
                    'mat-option:has-text("Submission of documents"), '
                    'mat-option:has-text("Submission"), '
                    'mat-option:has-text("Подача документов"), '
                    'option:has-text("Submission")'
                )
                if await submission_option.count() > 0:
                    await submission_option.first.click()
                    logger.info("Выбрана подкатегория: Submission of documents")
                    await self.human_delay()
            
            # Нажимаем кнопку "Продолжить" / "Continue"
            continue_button = self.page.locator(
                'button:has-text("Продолжить"), '
                'button:has-text("Continue"), '
                'button:has-text("Next"), '
                'button:has-text("Далее"), '
                'button[type="submit"]'
            )
            
            if await continue_button.count() > 0:
                await continue_button.first.click()
                logger.info("Нажата кнопка 'Продолжить'")
                await self.human_delay(2, 4)
            
            return True
            
        except Exception as e:
            logger.error(f"Ошибка выбора параметров: {e}")
            return False
    
    async def check_slot_availability(self) -> Dict[str, Any]:
        """
        Проверка доступности слотов
        
        Returns:
            Словарь с результатом проверки
        """
        logger.info("Проверка доступности слотов...")
        
        result = {
            "available": False,
            "message": "",
            "date_info": None,
            "timestamp": datetime.now().isoformat()
        }
        
        try:
            await self.human_delay(1, 2)
            
            # #region agent log - H5: Slot page analysis
            current_url = self.page.url
            page_text_full = await self.page.locator('body').inner_text()
            debug_log("vfs_bot.py:slots:page_analysis", "Slot availability page", {"url": current_url, "body_text": page_text_full[:2000]}, "H5")
            # #endregion
            
            # Ищем сообщение об отсутствии слотов
            no_slots_messages = [
                "No appointment slots are currently available",
                "нет доступных",
                "слоты недоступны",
                "Currently no slots available",
                "No slots available",
                "Appointment slots are not available",
                "no available",
                "not available"
            ]
            
            page_content = await self.page.content()
            page_text = await self.page.locator('body').inner_text()
            
            # Проверяем на сообщения об отсутствии слотов
            for msg in no_slots_messages:
                if msg.lower() in page_text.lower():
                    result["message"] = "Слоты недоступны"
                    logger.info(f"Слоты недоступны: найдено сообщение '{msg}'")
                    return result
            
            # Ищем информацию о доступных слотах
            # Это может быть календарь, дата или другой элемент
            slot_info = self.page.locator(
                '.available-slot, '
                '.slot-date, '
                '.appointment-date, '
                '[class*="available"], '
                '[class*="slot"]'
            )
            
            if await slot_info.count() > 0:
                date_text = await slot_info.first.text_content()
                result["available"] = True
                result["date_info"] = date_text.strip()
                result["message"] = f"Найден слот: {date_text.strip()}"
                logger.info(f"СЛОТ НАЙДЕН: {date_text}")
                return result
            
            # Ищем календарь с доступными датами
            calendar = self.page.locator('.calendar, [class*="calendar"], mat-calendar')
            if await calendar.count() > 0:
                # Ищем доступные даты в календаре
                available_dates = self.page.locator(
                    '.mat-calendar-body-cell:not(.mat-calendar-body-disabled), '
                    '.calendar-day:not(.disabled), '
                    '[class*="available-date"]'
                )
                
                if await available_dates.count() > 0:
                    first_date = await available_dates.first.text_content()
                    result["available"] = True
                    result["date_info"] = f"Доступна дата: {first_date.strip()}"
                    result["message"] = result["date_info"]
                    logger.info(f"СЛОТ НАЙДЕН В КАЛЕНДАРЕ: {first_date}")
                    return result
            
            # Делаем скриншот для анализа
            screenshot_path = f"screenshot_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
            await self.page.screenshot(path=screenshot_path)
            logger.info(f"Скриншот сохранен: {screenshot_path}")
            
            # #region agent log - H5: Unknown status
            debug_log("vfs_bot.py:slots:unknown", "Slot status unknown", {"screenshot": screenshot_path}, "H5")
            # #endregion
            
            result["message"] = "Статус неопределен - см. скриншот"
            return result
            
        except Exception as e:
            # #region agent log - H5: Error
            debug_log("vfs_bot.py:slots:error", "Error checking slots", {"error": str(e)}, "H5")
            # #endregion
            logger.error(f"Ошибка проверки слотов: {e}")
            result["message"] = f"Ошибка: {str(e)}"
            return result
    
    async def single_check(self) -> Dict[str, Any]:
        """
        Выполнить одну полную проверку
        
        Returns:
            Результат проверки
        """
        self.checks_count += 1
        logger.info(f"=== Проверка #{self.checks_count} | Аккаунт: {self.current_account['name']} ===")
        
        result = {
            "success": False,
            "slot_available": False,
            "message": "",
            "account": self.current_account["name"]
        }
        
        try:
            # Инициализируем браузер
            await self.init_browser()
            
            # Авторизация
            if not await self.login():
                result["message"] = "Ошибка авторизации"
                self.retry_count += 1
                
                if self.retry_count >= MONITORING["max_retries_per_account"]:
                    self.rotate_account("Превышено количество попыток")
                
                return result
            
            # Переход к записи
            if not await self.navigate_to_booking():
                result["message"] = "Ошибка перехода к записи"
                return result
            
            # Выбор параметров
            if not await self.select_appointment_options():
                result["message"] = "Ошибка выбора параметров"
                return result
            
            # Проверка слотов
            slot_result = await self.check_slot_availability()
            
            result["success"] = True
            result["slot_available"] = slot_result["available"]
            result["message"] = slot_result["message"]
            result["date_info"] = slot_result.get("date_info")
            
            # Уведомление если слот найден
            if slot_result["available"]:
                self.slots_found_count += 1
                if TELEGRAM.get("notify_on_slot_found"):
                    self.notifier.notify_slot_found(
                        date_info=slot_result.get("date_info", "Информация недоступна"),
                        account=self.current_account["name"],
                        center=VFS_CONFIG["center"]
                    )
            
            return result
            
        except Exception as e:
            logger.error(f"Ошибка при проверке: {e}")
            result["message"] = str(e)
            
            if TELEGRAM.get("notify_on_error"):
                self.notifier.notify_error(str(e), self.current_account["name"])
            
            return result
            
        finally:
            await self.close_browser()
    
    async def run_monitoring(self):
        """Запустить циклический мониторинг"""
        logger.info("=" * 60)
        logger.info("ЗАПУСК МОНИТОРИНГА VFS GLOBAL")
        logger.info(f"Аккаунтов: {len(self.accounts)}")
        logger.info(f"Прокси: {len(self.proxies) if self.proxies[0] else 0}")
        logger.info(f"Интервал: {MONITORING['min_interval']}-{MONITORING['max_interval']} сек")
        logger.info("=" * 60)
        
        self.notifier.notify_start()
        self.running = True
        
        try:
            while self.running:
                # Выполняем проверку
                result = await self.single_check()
                
                # Логируем результат
                status = "✅ СЛОТ НАЙДЕН!" if result["slot_available"] else "❌ Нет слотов"
                logger.info(f"Результат: {status} | {result['message']}")
                
                if result["slot_available"]:
                    # Слот найден - можно остановить или продолжить
                    logger.info("🎉 СЛОТ НАЙДЕН! Проверьте Telegram или сайт!")
                    # Можно раскомментировать следующую строку чтобы остановить после нахождения
                    # break
                
                # Ротация аккаунта для следующей проверки
                self.rotate_account("Плановая ротация")
                self.rotate_proxy()
                
                # Ожидание перед следующей проверкой
                wait_time = random.randint(
                    MONITORING["min_interval"],
                    MONITORING["max_interval"]
                )
                logger.info(f"Следующая проверка через {wait_time} секунд...")
                await asyncio.sleep(wait_time)
                
        except KeyboardInterrupt:
            logger.info("Остановка по Ctrl+C")
        except Exception as e:
            logger.error(f"Критическая ошибка: {e}")
            self.notifier.notify_error(str(e))
        finally:
            self.running = False
            self.notifier.notify_stop()
            logger.info(f"Мониторинг завершен. Проверок: {self.checks_count}, Слотов найдено: {self.slots_found_count}")
    
    async def run_single_check(self):
        """Выполнить одну проверку (для тестирования)"""
        logger.info("Выполнение одиночной проверки...")
        result = await self.single_check()
        
        print("\n" + "=" * 50)
        print("РЕЗУЛЬТАТ ПРОВЕРКИ:")
        print(f"  Успех: {result['success']}")
        print(f"  Слот доступен: {result['slot_available']}")
        print(f"  Сообщение: {result['message']}")
        print(f"  Аккаунт: {result['account']}")
        if result.get('date_info'):
            print(f"  Дата: {result['date_info']}")
        print("=" * 50)
        
        return result


async def main():
    """Главная функция"""
    import argparse
    
    parser = argparse.ArgumentParser(description='VFS Global Bot - Мониторинг слотов')
    parser.add_argument('--single', action='store_true', help='Выполнить одну проверку')
    parser.add_argument('--monitor', action='store_true', help='Запустить мониторинг')
    args = parser.parse_args()
    
    bot = VFSBot()
    
    if args.single:
        await bot.run_single_check()
    else:
        await bot.run_monitoring()


if __name__ == "__main__":
    asyncio.run(main())

