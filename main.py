"""main.py — единая точка запуска безопасного помощника записи."""

import asyncio
import logging

from config import setup_logging, logger
from notifier import Notifier
from vfs_bot import VFSAutomation


async def main() -> int:
    bot = VFSAutomation()
    notifier = Notifier()
    try:
        await bot.start_session()
        await bot.navigate_to_booking()
        if await bot.poll_availability():
            screenshot = await bot.book_slot()
            await notifier.send(
                "Найден слот. Проверьте страницу и подтвердите бронирование вручную.",
                screenshot,
            )
            return 0
        await notifier.send("Свободных слотов не найдено за отведённое время.")
        return 1
    except Exception:
        logger.exception("Ошибка выполнения")
        await notifier.send(
            "Ошибка VFS Bot. Требуется проверка; данные заявителя не отправлены."
        )
        return 2
    finally:
        await bot.cleanup()


if __name__ == "__main__":
    setup_logging(level=logging.INFO)
    raise SystemExit(asyncio.run(main()))
