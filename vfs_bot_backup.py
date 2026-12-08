"""
vfs_bot.py — безопасный помощник записи: один пользователь, без обхода защиты.

Требует ручного входа и прохождения капчи. Селекторы формы нужно сверить
с текущей версией сайта VFS. Запуск: python main.py
"""

import asyncio
import json
import logging
import random
from pathlib import Path
from typing import Any

from playwright.async_api import Page, Playwright, async_playwright

from config import (
    VFS_LOGIN_URL,
    VFS_BOOKING_URL,
    APPLICANT_FILE,
    OUTPUT_DIR,
    POLL_INTERVAL_MIN,
    POLL_INTERVAL_MAX,
)
from retry import ChallengeRequired, goto_with_retry

log = logging.getLogger("vfs_bot")


class VFSAutomation:
    def __init__(self) -> None:
        self.playwright: Playwright | None = None
        self.context: Any = None
        self.page: Page | None = None
        self.applicant: dict[str, str] = {}

    async def start_session(self) -> None:
        self.playwright = await async_playwright().start()
        self.context = await self.playwright.chromium.launch_persistent_context(
            user_data_dir=str(Path("data/browser-profile").resolve()),
            headless=False,
            locale="ru-RU",
            timezone_id="Europe/Moscow",
            viewport={"width": 1366, "height": 768},
        )
        self.page = self.context.pages[0] if self.context.pages else await self.context.new_page()
        self.page.set_default_timeout(15_000)
        log.info("Браузер запущен. Вход и капча выполняются вручную.")

    async def solve_captcha(self, timeout_s: int = 600) -> None:
        """Ожидает ручного прохождения капчи; токены не извлекаются."""
        if self.page is None:
            raise RuntimeError("Сессия не запущена")
        log.warning("Пройти капчу в открытом браузере в течение %s секунд", timeout_s)
        for _ in range(timeout_s):
            url = self.page.url
            if "login" in url or "dashboard" in url or "book" in url:
                log.info("Капча пройдена, переход выполнен: %s", url)
                return
            await asyncio.sleep(1)
        raise TimeoutError("Капча не пройдена вручную")

    async def navigate_to_booking(self) -> None:
        if self.page is None:
            raise RuntimeError("Сессия не запущена")
        if APPLICANT_FILE.exists():
            self.applicant = json.loads(APPLICANT_FILE.read_text(encoding="utf-8"))
        else:
            log.warning("Файл %s отсутствует; данные не заполняются", APPLICANT_FILE)

        await goto_with_retry(self.page, VFS_LOGIN_URL)
        log.info("Войти вручную, затем открыть страницу записи и нажать Enter в терминале.")
        await asyncio.to_thread(input)

        if "login" in self.page.url:
            raise ChallengeRequired("Вход не завершён. Повторите после ручного входа.")

        await goto_with_retry(self.page, VFS_BOOKING_URL)

    async def check_availability(self) -> bool:
        """Возвращает True, если на странице найдена доступная дата."""
        if self.page is None:
            raise RuntimeError("Сессия не запущена")
        selector = self.page.locator("[data-slot-available]")
        if await selector.count() > 0:
            log.debug("Найдено слотов: %d", await selector.count())
            return True
        return False

    async def poll_availability(self, max_minutes: int = 60) -> bool:
        deadline = asyncio.get_running_loop().time() + max_minutes * 60
        while asyncio.get_running_loop().time() < deadline:
            if await self.check_availability():
                log.info("Найден доступный слот")
                return True
            log.info("Слотов нет; следующая проверка через паузу")
            await self.page.reload(wait_until="domcontentloaded")
            await asyncio.sleep(random.uniform(POLL_INTERVAL_MIN, POLL_INTERVAL_MAX))
        return False

    async def book_slot(self) -> Path:
        """Сохраняет скриншот и оставляет финальную отправку пользователю."""
        if self.page is None:
            raise RuntimeError("Сессия не запущена")
        OUTPUT_DIR.mkdir(exist_ok=True)
        path = OUTPUT_DIR / "booking-review.png"
        await self.page.screenshot(path=str(path), full_page=True)
        log.info("Скриншот сохранён: %s. Проверьте и отправьте форму вручную.", path)
        return path

    async def cleanup(self) -> None:
        if self.context is not None:
            await self.context.close()
        if self.playwright is not None:
            await self.playwright.stop()
        log.info("Сессия закрыта")


async def main() -> None:
    bot = VFSAutomation()
    try:
        await bot.start_session()
        await bot.navigate_to_booking()
        if await bot.poll_availability():
            await bot.book_slot()
        else:
            log.warning("Слот не найден за отведённое время")
    finally:
        await bot.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
