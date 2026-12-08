"""notifier.py — Telegram-уведомления о результате без отправки данных заявителя."""

import asyncio
import logging
import os
from pathlib import Path

import httpx

log = logging.getLogger("vfs_bot.notifier")


class Notifier:
    def __init__(self) -> None:
        self.token = os.getenv("TELEGRAM_BOT_TOKEN", "")
        self.chat_id = os.getenv("TELEGRAM_CHAT_ID", "")

    @property
    def enabled(self) -> bool:
        return bool(self.token and self.chat_id)

    async def send(self, text: str, screenshot: Path | None = None) -> bool:
        """Отправляет короткий статус и опционально скриншот."""
        if not self.enabled:
            log.warning("TELEGRAM_BOT_TOKEN/CHAT_ID не заданы; уведомление пропущено")
            return False
        url = (
            f"https://api.telegram.org/bot{self.token}/sendPhoto"
            if screenshot
            else f"https://api.telegram.org/bot{self.token}/sendMessage"
        )
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                if screenshot:
                    with screenshot.open("rb") as image:
                        response = await client.post(
                            url,
                            data={"chat_id": self.chat_id, "caption": text[:1024]},
                            files={"photo": image},
                        )
                else:
                    response = await client.post(
                        url, json={"chat_id": self.chat_id, "text": text[:4096]}
                    )
            response.raise_for_status()
            body = response.json()
            if not body.get("ok"):
                raise RuntimeError(f"Telegram API вернул ok=false: {body}")
            return True
        except (httpx.HTTPError, OSError, RuntimeError):
            log.exception("Не удалось отправить уведомление")
            return False


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    ok = asyncio.run(Notifier().send("VFS Bot: проверка завершена."))
    raise SystemExit(0 if ok else 1)
