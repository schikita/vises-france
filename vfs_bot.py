"""
vfs_bot.py — полностью автоматический бот для записи в VFS Global.

Автоматический вход, решение капчи через API, мониторинг слотов.
Поддержка клиентов из базы данных.
"""

import asyncio
import json
import logging
import random
import sys
from pathlib import Path
from typing import Any, Optional

from playwright.async_api import Page, Playwright, async_playwright

from config import (
    VFS_LOGIN_URL,
    VFS_BOOKING_URL,
    APPLICANT_FILE,
    OUTPUT_DIR,
    POLL_INTERVAL_MIN,
    POLL_INTERVAL_MAX,
)
from captcha_solver import CaptchaSolver
from retry import ChallengeRequired, goto_with_retry
from database import db

log = logging.getLogger("vfs_bot")


class VFSAutomation:
    def __init__(self, client_id: Optional[int] = None) -> None:
        """
        Инициализация бота.
        
        Args:
            client_id: ID клиента из базы данных. Если не указан, используются
                      данные из config.py
        """
        self.client_id = client_id
        self.client_data = None
        self.playwright: Playwright | None = None
        self.context: Any = None
        self.page: Page | None = None
        self.applicant: dict[str, str] = {}
        self.captcha_solver: Optional[CaptchaSolver] = None
        
        # Загрузка данных клиента из БД, если указан client_id
        if client_id:
            self.client_data = db.get_client(client_id)
            if self.client_data:
                log.info(f"Загружены данные клиента ID {client_id}: {self.client_data['name'] or self.client_data['username']}")
            else:
                log.warning(f"Клиент с ID {client_id} не найден!")

    async def start_session(self) -> None:
        """Запуск браузера и инициализация решателя капчи."""
        self.playwright = await async_playwright().start()
        
        # Используем headless=True для сервера, headless=False для отладки
        from config import HEADLESS
        self.context = await self.playwright.chromium.launch_persistent_context(
            user_data_dir=str(Path("data/browser-profile").resolve()),
            headless=HEADLESS,
            locale="ru-RU",
            timezone_id="Europe/Moscow",
            viewport={"width": 1366, "height": 768},
        )
        self.page = self.context.pages[0] if self.context.pages else await self.context.new_page()
        self.page.set_default_timeout(15_000)
        
        # Инициализация решателя капчи
        from config import CAPTCHA_API_KEY, CAPTCHA_SERVICE
        if CAPTCHA_API_KEY:
            self.captcha_solver = CaptchaSolver(
                api_key=CAPTCHA_API_KEY,
                service=CAPTCHA_SERVICE
            )
            log.info("Решатель капчи инициализирован: %s", CAPTCHA_SERVICE)
        else:
            log.warning("API ключ капчи не задан. Автоматическое решение будет отключено.")

    async def solve_captcha_on_page(self) -> bool:
        """
        Автоматически ищет капчу на странице и решает её.
        Возвращает True, если капча была найдена и решена.
        """
        if not self.captcha_solver:
            log.warning("Решатель капчи не настроен. Пропуск решения.")
            return False

        try:
            # Ищем элемент reCAPTCHA или hCaptcha
            # VFS часто использует Google reCAPTCHA v2
            recaptcha_element = await self.page.wait_for_selector(
                ".g-recaptcha, [data-sitekey]", 
                timeout=10_000, 
                state="visible"
            )
            
            # Получаем sitekey
            sitekey = await recaptcha_element.get_attribute("data-sitekey")
            if not sitekey:
                # Пробуем найти через JS, если атрибут скрыт
                sitekey = await self.page.evaluate("""
                    () => {
                        const el = document.querySelector('.g-recaptcha');
                        return el ? el.dataset.sitekey : null;
                    }
                """)

            if not sitekey:
                log.debug("Sitekey не найден, возможно капча уже решена или её нет.")
                return False

            log.info("Найдена капча с sitekey: %s", sitekey[:10] + "...")
            
            # Решаем капчу
            token = await self.captcha_solver.solve_recaptcha_v2(
                sitekey=sitekey,
                page_url=self.page.url
            )
            
            # Инжектируем токен в браузер
            await self.page.evaluate(f"""
                () => {{
                    const callback = Object.keys(grecaptcha._callbacks).find(k => grecaptcha._callbacks[k]);
                    if (callback) {{
                        grecaptcha._callbacks[callback].push('{token}');
                        grecaptcha._responses['{sitekey}'] = '{token}';
                    }}
                }}
            """)
            
            # Нажимаем на чекбокс капчи (иногда нужно явно кликнуть)
            try:
                await recaptcha_element.click(timeout=2000)
                await asyncio.sleep(2) # Даем время на проверку
            except Exception:
                pass

            log.info("Капча успешно решена и внедрена.")
            return True

        except Exception as e:
            log.debug("Капча не найдена или ошибка: %s", e)
            return False

    async def login(self) -> None:
        """Автоматический вход в аккаунт VFS."""
        # Определяем логин и пароль
        if self.client_data:
            username = self.client_data['username']
            password = self.client_data['password']
            client_name = self.client_data['name'] or self.client_data['username']
            log.info(f"Вход как клиент: {client_name}")
        else:
            from config import VFS_USERNAME, VFS_PASSWORD
            username = VFS_USERNAME
            password = VFS_PASSWORD
            client_name = "Неизвестно"
            log.info("Вход с данными из config.py")
        
        log.info("Переход на страницу входа...")
        await goto_with_retry(self.page, VFS_LOGIN_URL)
        
        # Ждем загрузки формы логина
        try:
            # Стандартные селекторы для VFS (могут меняться, нужно актуализировать)
            await self.page.wait_for_selector('input[name="username"], input[name="email"]', timeout=15_000)
        except Exception:
            log.warning("Не удалось найти стандартные поля логина. Пробуем универсальный поиск.")

        # Ввод логина и пароля
        # Примечание: селекторы нужно проверить на актуальной версии сайта
        username_selector = 'input[name="username"], input[name="email"], input[type="text"]'
        password_selector = 'input[name="password"], input[type="password"]'
        
        # Ждем появления полей
        await self.page.wait_for_selector(username_selector, timeout=10_000)
        await self.page.wait_for_selector(password_selector, timeout=10_000)

        # Вводим данные
        await self.page.fill(username_selector, username)
        await self.page.fill(password_selector, password)
        
        log.info("Данные для входа введены.")

        # Решаем капчу, если она появилась
        await self.solve_captcha_on_page()

        # Нажимаем кнопку входа
        # Ищем кнопку по тексту или классу
        submit_button = await self.page.query_selector('button[type="submit"], .btn-login, .btn-primary')
        if submit_button:
            await submit_button.click()
            log.info("Кнопка входа нажата.")
        else:
            log.warning("Кнопка входа не найдена, пробуем Enter в поле пароля.")
            await self.page.keyboard.press("Enter")

        # Ждем перехода после входа
        try:
            # Ждем загрузки следующей страницы (например, дашборда или выбора визы)
            await self.page.wait_for_url("**/dashboard**", timeout=30_000)
            log.info("Успешный вход в аккаунт.")
        except Exception:
            log.warning("Переход после входа не подтвержден URL. Проверяем состояние вручную или продолжаем.")

    async def navigate_to_booking(self) -> None:
        """Переход к странице бронирования."""
        if self.page is None:
            raise RuntimeError("Сессия не запущена")
        if APPLICANT_FILE.exists():
            self.applicant = json.loads(APPLICANT_FILE.read_text(encoding="utf-8"))
            log.info("Загружены данные заявителя из %s", APPLICANT_FILE)
        else:
            log.warning("Файл %s отсутствует; данные не заполняются", APPLICANT_FILE)

        await goto_with_retry(self.page, VFS_BOOKING_URL)
        log.info("Переход к странице бронирования выполнен.")

    async def check_availability(self) -> bool:
        """Возвращает True, если на странице найдена доступная дата."""
        # Селекторы могут меняться, нужно актуализировать под текущий дизайн VFS
        # Пример: поиск элементов с классом available или атрибутом data-slot
        selectors = [
            "[data-slot-available]",
            ".slot-available",
            ".available-date",
            "button:has-text('Book')"
        ]
        
        for selector in selectors:
            try:
                count = await self.page.locator(selector).count()
                if count > 0:
                    log.debug("Найдено доступных элементов по селектору %s: %d", selector, count)
                    return True
            except Exception:
                continue
        return False

    async def poll_availability(self, max_minutes: int = 60) -> bool:
        """Мониторинг доступности слотов в течение заданного времени."""
        deadline = asyncio.get_running_loop().time() + max_minutes * 60
        while asyncio.get_running_loop().time() < deadline:
            if await self.check_availability():
                log.info("Найден доступный слот!")
                return True
            log.info("Слотов нет; следующая проверка через паузу...")
            await self.page.reload(wait_until="domcontentloaded")
            await asyncio.sleep(random.uniform(POLL_INTERVAL_MIN, POLL_INTERVAL_MAX))
        return False

    async def book_slot(self) -> Path:
        """
        Попытка забронировать слот.
        Если требуется ручная верификация (оплата, документы), делает скриншот.
        """
        if self.page is None:
            raise RuntimeError("Сессия не запущена")
        
        # Пытаемся нажать кнопку бронирования
        try:
            # Ищем кнопку бронирования
            book_button = await self.page.query_selector('button:has-text("Book"), .btn-book, .btn-primary:has-text("Confirm")')
            if book_button:
                await book_button.click()
                log.info("Кнопка бронирования нажата.")
                await asyncio.sleep(3)
            
            # Делаем скриншот для верификации
            OUTPUT_DIR.mkdir(exist_ok=True)
            path = OUTPUT_DIR / "booking-review.png"
            await self.page.screenshot(path=str(path), full_page=True)
            log.info("Скриншот сохранён: %s. Проверьте статус бронирования.", path)
            
            # Сохраняем бронирование в базу данных
            if self.client_data:
                db.add_booking(
                    client_id=self.client_data['id'],
                    status='pending',
                    screenshot_path=str(path)
                )
                log.info("Бронирование сохранено в базу данных.")
            
            # Отправляем уведомление в Telegram (если настроено)
            # await notifier.notify(f"Слот найден и забронирован! Скриншот: {path}")
            
            return path
        except Exception as e:
            log.error("Ошибка при бронировании: %s", e)
            OUTPUT_DIR.mkdir(exist_ok=True)
            path = OUTPUT_DIR / "booking-review.png"
            await self.page.screenshot(path=str(path), full_page=True)
            return path

    async def cleanup(self) -> None:
        if self.context is not None:
            await self.context.close()
        if self.playwright is not None:
            await self.playwright.stop()
        log.info("Сессия закрыта")


async def main(client_id: Optional[int] = None) -> None:
    """
    Основная функция запуска бота.
    
    Args:
        client_id: ID клиента из базы данных (необязательно)
    """
    bot = VFSAutomation(client_id=client_id)
    try:
        await bot.start_session()
        
        # 1. Автоматический вход
        await bot.login()
        
        # 2. Переход к бронированию
        await bot.navigate_to_booking()
        
        # 3. Мониторинг слотов
        if await bot.poll_availability(max_minutes=60):
            # 4. Бронирование
            await bot.book_slot()
        else:
            log.warning("Слот не найден за отведённое время")
            
    finally:
        await bot.cleanup()


if __name__ == "__main__":
    # Поддержка ID клиента как аргумента командной строки
    client_id = None
    if len(sys.argv) > 1:
        try:
            client_id = int(sys.argv[1])
            log.info(f"Запуск бота для клиента с ID: {client_id}")
        except ValueError:
            log.warning(f"Некорректный ID клиента: {sys.argv[1]}. Запуск с данными из config.py")
    
    asyncio.run(main(client_id=client_id))
