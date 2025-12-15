# -*- coding: utf-8 -*-
"""
Скрипт для определения типа капчи на VFS Global
"""

import asyncio
from playwright.async_api import async_playwright

# Stealth - опционально
try:
    from playwright_stealth import stealth_async
    STEALTH_AVAILABLE = True
except ImportError:
    STEALTH_AVAILABLE = False

async def check_captcha_type():
    print("🔍 Проверяю тип капчи на VFS Global...")
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            viewport={"width": 1920, "height": 1080}
        )
        page = await context.new_page()
        if STEALTH_AVAILABLE:
            try:
                await stealth_async(page)
            except:
                pass
        
        try:
            # Переходим на страницу входа
            await page.goto("https://visa.vfsglobal.com/rus/ru/bgr/login", wait_until="networkidle", timeout=60000)
            await asyncio.sleep(3)
            
            print(f"\n📍 URL: {page.url}")
            print(f"📄 Заголовок: {await page.title()}")
            
            # Проверяем типы капчи
            print("\n🔎 Поиск капчи на странице...")
            
            # 1. reCAPTCHA v2 (стандартная)
            recaptcha_v2 = await page.locator('iframe[src*="recaptcha"]').count()
            g_recaptcha = await page.locator('.g-recaptcha').count()
            
            # 2. reCAPTCHA v3 (invisible)
            recaptcha_v3_script = await page.locator('script[src*="recaptcha"][src*="v3"]').count()
            invisible_recaptcha = await page.locator('[data-size="invisible"]').count()
            
            # 3. hCaptcha
            hcaptcha = await page.locator('.h-captcha, iframe[src*="hcaptcha"]').count()
            
            # 4. Другие капчи
            funcaptcha = await page.locator('iframe[src*="funcaptcha"]').count()
            turnstile = await page.locator('iframe[src*="turnstile"], .cf-turnstile').count()
            
            # Получаем site key если есть
            site_key = await page.evaluate('''() => {
                const el = document.querySelector('[data-sitekey], .g-recaptcha, .h-captcha');
                return el ? el.getAttribute('data-sitekey') : null;
            }''')
            
            # Выводим результаты
            print("\n" + "="*50)
            print("📊 РЕЗУЛЬТАТЫ АНАЛИЗА:")
            print("="*50)
            
            if recaptcha_v2 > 0 or g_recaptcha > 0:
                print("✅ reCAPTCHA v2 (checkbox) - ОБНАРУЖЕНА")
                print("   Сервис: CapSolver, 2captcha, Anti-Captcha")
                print("   Тип задачи: ReCaptchaV2TaskProxyless")
            
            if recaptcha_v3_script > 0 or invisible_recaptcha > 0:
                print("✅ reCAPTCHA v3 (invisible) - ОБНАРУЖЕНА")
                print("   Сервис: CapSolver, 2captcha")
                print("   Тип задачи: ReCaptchaV3TaskProxyless")
            
            if hcaptcha > 0:
                print("✅ hCaptcha - ОБНАРУЖЕНА")
                print("   Сервис: CapSolver, 2captcha")
                print("   Тип задачи: HCaptchaTaskProxyless")
            
            if turnstile > 0:
                print("✅ Cloudflare Turnstile - ОБНАРУЖЕНА")
                print("   Сервис: CapSolver")
                print("   Тип задачи: AntiTurnstileTaskProxyLess")
            
            if funcaptcha > 0:
                print("✅ FunCaptcha - ОБНАРУЖЕНА")
            
            if site_key:
                print(f"\n🔑 Site Key: {site_key}")
            
            if recaptcha_v2 == 0 and recaptcha_v3_script == 0 and hcaptcha == 0 and turnstile == 0:
                print("❓ Капча не обнаружена на странице входа")
                print("   Возможно появится после ввода логина/пароля")
            
            # Смотрим все iframes
            iframes = await page.locator('iframe').all()
            if iframes:
                print(f"\n📦 Найдено iframe'ов: {len(iframes)}")
                for i, iframe in enumerate(iframes[:5]):
                    src = await iframe.get_attribute('src')
                    print(f"   {i+1}. {src[:80] if src else 'no src'}...")
            
            print("\n" + "="*50)
            print("💡 РЕКОМЕНДАЦИЯ:")
            print("="*50)
            print("Используйте CapSolver - он поддерживает ВСЕ типы капч")
            print("и стоит дешевле (~$0.8-1.5 за 1000 решений)")
            print("\nСайт: https://capsolver.com")
            print("="*50)
            
            input("\nНажмите Enter для закрытия браузера...")
            
        except Exception as e:
            print(f"❌ Ошибка: {e}")
        finally:
            await browser.close()

if __name__ == "__main__":
    asyncio.run(check_captcha_type())

