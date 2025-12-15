# -*- coding: utf-8 -*-
"""
Модуль для решения капчи через различные сервисы
Поддерживает: 2captcha, anti-captcha, capsolver
"""

import time
import requests
import base64
import logging
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)


class CapSolverSolver:
    """Решатель капчи через capsolver.com (рекомендуется)"""
    
    def __init__(self, api_key: str, timeout: int = 120):
        self.api_key = api_key
        self.timeout = timeout
        self.base_url = "https://api.capsolver.com"
    
    def solve_recaptcha_v2(self, site_key: str, page_url: str) -> str:
        """Решить reCAPTCHA v2"""
        logger.info(f"CapSolver: Отправка reCAPTCHA v2... site_key={site_key[:20]}...")
        
        payload = {
            "clientKey": self.api_key,
            "task": {
                "type": "ReCaptchaV2TaskProxyLess",
                "websiteURL": page_url,
                "websiteKey": site_key
            }
        }
        
        try:
            response = requests.post(f"{self.base_url}/createTask", json=payload, timeout=30)
            result = response.json()
            
            if result.get("errorId") != 0:
                raise Exception(f"Ошибка CapSolver: {result.get('errorDescription')}")
            
            task_id = result["taskId"]
            logger.info(f"Задача создана, task_id={task_id}")
            
            return self._wait_for_result(task_id)
            
        except Exception as e:
            logger.error(f"Ошибка CapSolver: {e}")
            raise
    
    def solve_recaptcha_v3(self, site_key: str, page_url: str, action: str = "verify") -> str:
        """Решить reCAPTCHA v3"""
        logger.info(f"CapSolver: Отправка reCAPTCHA v3...")
        
        payload = {
            "clientKey": self.api_key,
            "task": {
                "type": "ReCaptchaV3TaskProxyLess",
                "websiteURL": page_url,
                "websiteKey": site_key,
                "pageAction": action
            }
        }
        
        try:
            response = requests.post(f"{self.base_url}/createTask", json=payload, timeout=30)
            result = response.json()
            
            if result.get("errorId") != 0:
                raise Exception(f"Ошибка: {result.get('errorDescription')}")
            
            task_id = result["taskId"]
            return self._wait_for_result(task_id)
            
        except Exception as e:
            logger.error(f"Ошибка CapSolver reCAPTCHA v3: {e}")
            raise
    
    def solve_hcaptcha(self, site_key: str, page_url: str) -> str:
        """Решить hCaptcha"""
        logger.info(f"CapSolver: Отправка hCaptcha...")
        
        payload = {
            "clientKey": self.api_key,
            "task": {
                "type": "HCaptchaTaskProxyLess",
                "websiteURL": page_url,
                "websiteKey": site_key
            }
        }
        
        try:
            response = requests.post(f"{self.base_url}/createTask", json=payload, timeout=30)
            result = response.json()
            
            if result.get("errorId") != 0:
                raise Exception(f"Ошибка: {result.get('errorDescription')}")
            
            task_id = result["taskId"]
            return self._wait_for_result(task_id, captcha_type="hcaptcha")
            
        except Exception as e:
            logger.error(f"Ошибка CapSolver hCaptcha: {e}")
            raise
    
    def solve_image_captcha(self, image_base64: str) -> str:
        """Решить капчу по изображению"""
        logger.info("CapSolver: Отправка image captcha...")
        
        payload = {
            "clientKey": self.api_key,
            "task": {
                "type": "ImageToTextTask",
                "body": image_base64
            }
        }
        
        try:
            response = requests.post(f"{self.base_url}/createTask", json=payload, timeout=30)
            result = response.json()
            
            if result.get("errorId") != 0:
                raise Exception(f"Ошибка: {result.get('errorDescription')}")
            
            task_id = result["taskId"]
            return self._wait_for_result(task_id, captcha_type="image")
            
        except Exception as e:
            logger.error(f"Ошибка image captcha: {e}")
            raise
    
    def _wait_for_result(self, task_id: str, captcha_type: str = "recaptcha") -> str:
        """Ожидание результата"""
        payload = {
            "clientKey": self.api_key,
            "taskId": task_id
        }
        
        start_time = time.time()
        while time.time() - start_time < self.timeout:
            time.sleep(3)
            
            try:
                response = requests.post(f"{self.base_url}/getTaskResult", json=payload, timeout=30)
                result = response.json()
                
                if result.get("errorId") != 0:
                    raise Exception(f"Ошибка: {result.get('errorDescription')}")
                
                if result.get("status") == "ready":
                    solution = result.get("solution", {})
                    if captcha_type == "image":
                        return solution.get("text", "")
                    elif captcha_type == "hcaptcha":
                        return solution.get("gRecaptchaResponse", "")
                    return solution.get("gRecaptchaResponse", "")
                    
            except requests.RequestException as e:
                logger.warning(f"Ошибка запроса: {e}")
                continue
        
        raise Exception(f"Таймаут CapSolver ({self.timeout}с)")


class CaptchaSolverBase(ABC):
    """Базовый класс для решения капчи"""
    
    @abstractmethod
    def solve_recaptcha_v2(self, site_key: str, page_url: str) -> str:
        """Решить reCAPTCHA v2"""
        pass
    
    @abstractmethod
    def solve_image_captcha(self, image_base64: str) -> str:
        """Решить капчу по изображению"""
        pass


class TwoCaptchaSolver(CaptchaSolverBase):
    """Решатель капчи через 2captcha.com или rucaptcha.com"""
    
    def __init__(self, api_key: str, timeout: int = 120, domain: str = "2captcha.com"):
        self.api_key = api_key
        self.timeout = timeout
        self.base_url = f"http://{domain}"
        self.domain = domain
    
    def solve_turnstile(self, site_key: str, page_url: str) -> str:
        """
        Решить Cloudflare Turnstile
        
        Args:
            site_key: Ключ сайта (data-sitekey)
            page_url: URL страницы
            
        Returns:
            Токен решения
        """
        logger.info(f"Отправка Turnstile на решение... site_key={site_key[:20] if site_key else 'N/A'}...")
        
        submit_url = f"{self.base_url}/in.php"
        params = {
            "key": self.api_key,
            "method": "turnstile",
            "sitekey": site_key,
            "pageurl": page_url,
            "json": 1
        }
        
        try:
            response = requests.post(submit_url, data=params, timeout=30)
            result = response.json()
            
            if result.get("status") != 1:
                raise Exception(f"Ошибка отправки Turnstile: {result.get('request')}")
            
            task_id = result["request"]
            logger.info(f"Turnstile отправлен, task_id={task_id}")
            
            return self._wait_for_result(task_id)
            
        except Exception as e:
            logger.error(f"Ошибка решения Turnstile: {e}")
            raise
    
    def solve_recaptcha_v2(self, site_key: str, page_url: str) -> str:
        """
        Решить reCAPTCHA v2
        
        Args:
            site_key: Ключ сайта (data-sitekey)
            page_url: URL страницы с капчей
            
        Returns:
            Токен g-recaptcha-response
        """
        logger.info(f"Отправка reCAPTCHA v2 на решение... site_key={site_key[:20]}...")
        
        # Отправляем задачу
        submit_url = f"{self.base_url}/in.php"
        params = {
            "key": self.api_key,
            "method": "userrecaptcha",
            "googlekey": site_key,
            "pageurl": page_url,
            "json": 1
        }
        
        try:
            response = requests.post(submit_url, data=params, timeout=30)
            result = response.json()
            
            if result.get("status") != 1:
                raise Exception(f"Ошибка отправки капчи: {result.get('request')}")
            
            task_id = result["request"]
            logger.info(f"Капча отправлена, task_id={task_id}")
            
            # Ожидаем решения
            return self._wait_for_result(task_id)
            
        except Exception as e:
            logger.error(f"Ошибка решения reCAPTCHA: {e}")
            raise
    
    def solve_image_captcha(self, image_base64: str) -> str:
        """
        Решить капчу по изображению
        
        Args:
            image_base64: Изображение в base64
            
        Returns:
            Текст капчи
        """
        logger.info("Отправка изображения капчи на решение...")
        
        submit_url = f"{self.base_url}/in.php"
        params = {
            "key": self.api_key,
            "method": "base64",
            "body": image_base64,
            "json": 1
        }
        
        try:
            response = requests.post(submit_url, data=params, timeout=30)
            result = response.json()
            
            if result.get("status") != 1:
                raise Exception(f"Ошибка отправки капчи: {result.get('request')}")
            
            task_id = result["request"]
            logger.info(f"Капча отправлена, task_id={task_id}")
            
            return self._wait_for_result(task_id)
            
        except Exception as e:
            logger.error(f"Ошибка решения image captcha: {e}")
            raise
    
    def _wait_for_result(self, task_id: str) -> str:
        """Ожидание результата решения капчи"""
        result_url = f"{self.base_url}/res.php"
        params = {
            "key": self.api_key,
            "action": "get",
            "id": task_id,
            "json": 1
        }
        
        start_time = time.time()
        while time.time() - start_time < self.timeout:
            time.sleep(5)  # Проверяем каждые 5 секунд
            
            try:
                response = requests.get(result_url, params=params, timeout=30)
                result = response.json()
                
                if result.get("status") == 1:
                    token = result["request"]
                    logger.info("Капча успешно решена!")
                    return token
                elif result.get("request") == "CAPCHA_NOT_READY":
                    logger.debug("Капча еще решается...")
                    continue
                else:
                    raise Exception(f"Ошибка получения результата: {result.get('request')}")
                    
            except requests.RequestException as e:
                logger.warning(f"Ошибка запроса результата: {e}")
                continue
        
        raise Exception(f"Таймаут ожидания решения капчи ({self.timeout}с)")


class AntiCaptchaSolver(CaptchaSolverBase):
    """Решатель капчи через anti-captcha.com"""
    
    def __init__(self, api_key: str, timeout: int = 120):
        self.api_key = api_key
        self.timeout = timeout
        self.base_url = "https://api.anti-captcha.com"
    
    def solve_recaptcha_v2(self, site_key: str, page_url: str) -> str:
        """Решить reCAPTCHA v2"""
        logger.info(f"Отправка reCAPTCHA v2 на anti-captcha... site_key={site_key[:20]}...")
        
        # Создаем задачу
        create_task_url = f"{self.base_url}/createTask"
        payload = {
            "clientKey": self.api_key,
            "task": {
                "type": "RecaptchaV2TaskProxyless",
                "websiteURL": page_url,
                "websiteKey": site_key
            }
        }
        
        try:
            response = requests.post(create_task_url, json=payload, timeout=30)
            result = response.json()
            
            if result.get("errorId") != 0:
                raise Exception(f"Ошибка создания задачи: {result.get('errorDescription')}")
            
            task_id = result["taskId"]
            logger.info(f"Задача создана, task_id={task_id}")
            
            return self._wait_for_result(task_id)
            
        except Exception as e:
            logger.error(f"Ошибка решения reCAPTCHA: {e}")
            raise
    
    def solve_image_captcha(self, image_base64: str) -> str:
        """Решить капчу по изображению"""
        logger.info("Отправка изображения на anti-captcha...")
        
        create_task_url = f"{self.base_url}/createTask"
        payload = {
            "clientKey": self.api_key,
            "task": {
                "type": "ImageToTextTask",
                "body": image_base64
            }
        }
        
        try:
            response = requests.post(create_task_url, json=payload, timeout=30)
            result = response.json()
            
            if result.get("errorId") != 0:
                raise Exception(f"Ошибка создания задачи: {result.get('errorDescription')}")
            
            task_id = result["taskId"]
            return self._wait_for_result(task_id, is_image=True)
            
        except Exception as e:
            logger.error(f"Ошибка решения image captcha: {e}")
            raise
    
    def _wait_for_result(self, task_id: int, is_image: bool = False) -> str:
        """Ожидание результата"""
        get_result_url = f"{self.base_url}/getTaskResult"
        payload = {
            "clientKey": self.api_key,
            "taskId": task_id
        }
        
        start_time = time.time()
        while time.time() - start_time < self.timeout:
            time.sleep(5)
            
            try:
                response = requests.post(get_result_url, json=payload, timeout=30)
                result = response.json()
                
                if result.get("errorId") != 0:
                    raise Exception(f"Ошибка: {result.get('errorDescription')}")
                
                if result.get("status") == "ready":
                    solution = result.get("solution", {})
                    if is_image:
                        return solution.get("text", "")
                    return solution.get("gRecaptchaResponse", "")
                    
            except requests.RequestException as e:
                logger.warning(f"Ошибка запроса: {e}")
                continue
        
        raise Exception(f"Таймаут ожидания ({self.timeout}с)")


class ManualCaptchaSolver(CaptchaSolverBase):
    """Ручное решение капчи (пользователь решает сам)"""
    
    def __init__(self, timeout: int = 300):
        self.timeout = timeout
    
    def solve_recaptcha_v2(self, site_key: str, page_url: str) -> str:
        """Ожидание ручного решения reCAPTCHA"""
        logger.info("=" * 50)
        logger.info("ТРЕБУЕТСЯ РУЧНОЕ РЕШЕНИЕ КАПЧИ!")
        logger.info("Решите капчу в браузере и нажмите Enter...")
        logger.info("=" * 50)
        input("Нажмите Enter после решения капчи...")
        return "manual"
    
    def solve_image_captcha(self, image_base64: str) -> str:
        """Ручной ввод текста капчи"""
        logger.info("=" * 50)
        logger.info("ТРЕБУЕТСЯ ВВОД ТЕКСТА КАПЧИ!")
        text = input("Введите текст с изображения: ")
        return text


def get_captcha_solver(config: dict):
    """
    Получить решатель капчи на основе конфигурации
    
    Args:
        config: Словарь с настройками капчи
        
    Returns:
        Экземпляр решателя капчи
    """
    service = config.get("service", "manual").lower()
    api_key = config.get("api_key", "")
    timeout = config.get("timeout", 120)
    
    if service == "capsolver":
        if not api_key or "YOUR_" in api_key:
            logger.warning("API ключ CapSolver не настроен, используется ручной режим")
            return ManualCaptchaSolver(timeout)
        logger.info("Используется CapSolver для решения капчи")
        return CapSolverSolver(api_key, timeout)
    
    elif service == "rucaptcha":
        if not api_key or "YOUR_" in api_key:
            logger.warning("API ключ RuCaptcha не настроен, используется ручной режим")
            return ManualCaptchaSolver(timeout)
        logger.info("Используется RuCaptcha для решения капчи")
        return TwoCaptchaSolver(api_key, timeout, domain="rucaptcha.com")
    
    elif service == "2captcha":
        if not api_key or api_key == "YOUR_2CAPTCHA_API_KEY":
            logger.warning("API ключ 2captcha не настроен, используется ручной режим")
            return ManualCaptchaSolver(timeout)
        logger.info("Используется 2captcha для решения капчи")
        return TwoCaptchaSolver(api_key, timeout)
    
    elif service == "anticaptcha":
        if not api_key or "YOUR_" in api_key:
            logger.warning("API ключ anti-captcha не настроен, используется ручной режим")
            return ManualCaptchaSolver(timeout)
        logger.info("Используется Anti-Captcha для решения капчи")
        return AntiCaptchaSolver(api_key, timeout)
    
    else:
        logger.info("Используется ручной режим решения капчи")
        return ManualCaptchaSolver(timeout)

