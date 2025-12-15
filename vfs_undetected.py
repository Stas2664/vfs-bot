# -*- coding: utf-8 -*-
"""
VFS Global Bot - использует undetected-chromedriver
Не детектится как бот!
"""

import time
import logging
import sys
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
import pyautogui

from config import VFS_ACCOUNTS, VFS_CONFIG, CAPTCHA
from captcha_solver import get_captcha_solver

pyautogui.FAILSAFE = False

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger(__name__)


def click_turnstile_real(driver):
    """Реальный клик по Turnstile через pyautogui"""
    try:
        # Находим iframe Turnstile
        iframes = driver.find_elements(By.CSS_SELECTOR, 'iframe[src*="challenges.cloudflare.com"]')
        
        if not iframes:
            logger.warning("Turnstile iframe не найден")
            return False
        
        iframe = iframes[0]
        
        # Получаем позицию iframe
        location = iframe.location
        size = iframe.size
        
        # Позиция окна браузера
        window_x = driver.execute_script("return window.screenX || window.screenLeft || 0;")
        window_y = driver.execute_script("return window.screenY || window.screenTop || 0;")
        
        # Высота панели браузера (примерно 100px для Chrome)
        toolbar_height = driver.execute_script("return window.outerHeight - window.innerHeight;")
        
        # Координаты чекбокса (левая часть iframe)
        click_x = window_x + location['x'] + 28
        click_y = window_y + toolbar_height + location['y'] + size['height'] / 2
        
        logger.info(f"🖱️ Реальный клик по Turnstile: ({int(click_x)}, {int(click_y)})")
        
        # Плавное движение и клик
        pyautogui.moveTo(click_x, click_y, duration=0.3)
        time.sleep(0.2)
        pyautogui.click()
        
        logger.info("✅ Клик выполнен!")
        return True
        
    except Exception as e:
        logger.error(f"Ошибка клика: {e}")
        return False


def solve_turnstile_api(driver, captcha_solver):
    """Решение Turnstile через RuCaptcha API"""
    try:
        # Ищем sitekey
        sitekey = driver.execute_script('''
            const el = document.querySelector('[data-sitekey], .cf-turnstile');
            if (el) return el.getAttribute('data-sitekey');
            
            const iframe = document.querySelector('iframe[src*="challenges.cloudflare.com"]');
            if (iframe) {
                const match = iframe.src.match(/sitekey=([^&]+)/);
                if (match) return match[1];
            }
            return null;
        ''')
        
        if not sitekey:
            logger.warning("Sitekey не найден!")
            return False
        
        logger.info(f"Sitekey: {sitekey[:30]}...")
        
        # Решаем через RuCaptcha
        token = captcha_solver.solve_turnstile(sitekey, driver.current_url)
        
        if token:
            logger.info("✅ Токен получен от RuCaptcha!")
            
            # Вставляем токен и активируем форму
            driver.execute_script(f'''
                // Вставляем токен
                let inputs = document.querySelectorAll('[name="cf-turnstile-response"]');
                inputs.forEach(input => input.value = arguments[0]);
                
                // Создаём поле если нет
                if (inputs.length === 0) {{
                    const form = document.querySelector('form');
                    if (form) {{
                        const input = document.createElement('input');
                        input.type = 'hidden';
                        input.name = 'cf-turnstile-response';
                        input.value = arguments[0];
                        form.appendChild(input);
                    }}
                }}
                
                // Ищем и вызываем callback
                const turnstileEl = document.querySelector('.cf-turnstile, [data-sitekey]');
                if (turnstileEl) {{
                    const cbName = turnstileEl.getAttribute('data-callback');
                    if (cbName && typeof window[cbName] === 'function') {{
                        window[cbName](arguments[0]);
                    }}
                }}
                
                // Активируем кнопку
                const btn = document.querySelector('button[type="submit"]');
                if (btn) {{
                    btn.disabled = false;
                    btn.removeAttribute('disabled');
                }}
            ''', token)
            
            return True
    except Exception as e:
        logger.error(f"Ошибка API: {e}")
    
    return False


def run_vfs_bot():
    """Главная функция"""
    
    # Используем первый аккаунт (второй временно заблокирован)
    account = VFS_ACCOUNTS[0]
    captcha_solver = get_captcha_solver(CAPTCHA)
    
    logger.info("=" * 50)
    logger.info("VFS Bot - Undetected Chrome")
    logger.info(f"Аккаунт: {account['email']}")
    logger.info("=" * 50)
    
    # Настройки Chrome
    options = uc.ChromeOptions()
    options.add_argument("--start-maximized")
    options.add_argument("--lang=ru-RU")
    
    driver = None
    
    try:
        logger.info("Запуск браузера...")
        driver = uc.Chrome(options=options)
        logger.info("✅ Браузер запущен!")
        
        # Загружаем VFS
        logger.info("Загрузка VFS Global...")
        driver.get(VFS_CONFIG["login_url"])
        
        # Ждём загрузки
        time.sleep(5)
        
        # Главный цикл
        max_wait = 600
        start_time = time.time()
        
        while time.time() - start_time < max_wait:
            try:
                page_text = driver.find_element(By.TAG_NAME, 'body').text.lower()
            except:
                time.sleep(2)
                continue
            
            # Очередь
            if "очередь" in page_text or "queue" in page_text:
                logger.info("⏳ В очереди VFS...")
                time.sleep(10)
                continue
            
            # Ошибка сеанса
            if "сеанс истёк" in page_text:
                logger.info("⚠️ Сеанс истёк, обновляем...")
                driver.get(VFS_CONFIG["login_url"])
                time.sleep(5)
                continue
            
            # Ошибка 403 / блокировка
            if "403" in page_text or "page-not-found" in driver.current_url or "проблемы с разрешениями" in page_text:
                logger.warning("⚠️ Ошибка 403 - слишком много запросов!")
                logger.info("Ждём 60 секунд и пробуем снова...")
                time.sleep(60)
                driver.get(VFS_CONFIG["login_url"])
                time.sleep(5)
                continue
            
            # Форма входа
            try:
                email_input = driver.find_element(By.CSS_SELECTOR, 'input[formcontrolname="username"], input[type="email"], #email')
                password_input = driver.find_element(By.CSS_SELECTOR, 'input[type="password"], #password')
                
                logger.info("✅ Форма входа найдена!")
                
                # Закрываем cookies
                try:
                    cookie_btn = driver.find_element(By.ID, 'onetrust-accept-btn-handler')
                    cookie_btn.click()
                    logger.info("Cookie popup закрыт")
                    time.sleep(1)
                except:
                    pass
                
                # Вводим email
                logger.info(f"Вводим email: {account['email']}")
                email_input.clear()
                email_input.send_keys(account['email'])
                time.sleep(1)
                
                # Вводим пароль
                logger.info("Вводим пароль...")
                password_input.clear()
                password_input.send_keys(account['password'])
                time.sleep(2)
                
                # Ждём 7 секунд
                logger.info("⏳ Ждём 7 секунд...")
                time.sleep(7)
                
                # Пробуем кликнуть по Turnstile
                logger.info("🔐 Решаем Turnstile...")
                
                # Способ 1: Реальный клик
                clicked = click_turnstile_real(driver)
                
                if clicked:
                    logger.info("⏳ Ждём 10 секунд...")
                    time.sleep(10)
                
                # Нажимаем кнопку Войти
                time.sleep(2)
                logger.info("Нажимаем 'Войти'...")
                
                try:
                    # Пробуем разные селекторы для кнопки
                    btn_selectors = [
                        'button[type="submit"]',
                        'button.mat-raised-button',
                        'button.mdc-button',
                        'button:contains("Войти")',
                        '//button[contains(text(), "Войти")]',
                        'button.mat-mdc-raised-button',
                        'form button',
                        '.login-button',
                        'button[color="primary"]'
                    ]
                    
                    clicked = False
                    for selector in btn_selectors:
                        try:
                            if selector.startswith('//'):
                                btn = driver.find_element(By.XPATH, selector)
                            else:
                                btn = driver.find_element(By.CSS_SELECTOR, selector)
                            
                            if btn and btn.is_displayed():
                                btn.click()
                                clicked = True
                                logger.info(f"✅ Кликнули по кнопке: {selector}")
                                break
                        except:
                            continue
                    
                    if not clicked:
                        # JavaScript клик
                        logger.info("Пробуем JavaScript клик...")
                        driver.execute_script('''
                            const buttons = document.querySelectorAll('button');
                            for (let btn of buttons) {
                                if (btn.textContent.includes('Войти') || 
                                    btn.textContent.includes('Sign') ||
                                    btn.type === 'submit') {
                                    btn.click();
                                    break;
                                }
                            }
                        ''')
                        logger.info("✅ JavaScript клик выполнен!")
                        
                except Exception as e:
                    logger.error(f"Ошибка с кнопкой: {e}")
                
                logger.info("Ожидание авторизации...")
                time.sleep(10)
                
                # Проверяем результат
                if "dashboard" in driver.current_url:
                    logger.info("🎉 АВТОРИЗАЦИЯ УСПЕШНА!")
                    break
                elif "login" in driver.current_url:
                    logger.info("⚠️ Всё ещё на логине...")
                    continue
                else:
                    logger.info(f"URL: {driver.current_url}")
                    break
                    
            except NoSuchElementException:
                pass
            
            # Проверяем dashboard
            if "dashboard" in driver.current_url:
                logger.info("✅ Уже авторизованы!")
                break
            
            time.sleep(3)
        
        # Сохраняем скриншот
        driver.save_screenshot("vfs_result.png")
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
        if driver:
            driver.quit()


if __name__ == "__main__":
    print("=" * 50)
    print("  VFS Bot - UNDETECTED CHROME")
    print("=" * 50)
    print()
    print("Этот бот использует undetected-chromedriver")
    print("который не детектится как автоматизация!")
    print()
    run_vfs_bot()

