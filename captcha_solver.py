"""
captcha_solver.py — Интеграция с сервисами распознавания капчи.

Поддерживает:
  - 2Captcha
  - Anti-Captcha
  - reCAPTCHA v2 / v3 / hCaptcha

Логика:
  1. Детектируем тип капчи на странице (sitekey, тип).
  2. Отправляем задачу в API решателя.
  3. Поллим результат.
  4. Инжектируем токен в страницу через JS.
"""

import asyncio
import json
import logging
from typing import Optional

import httpx

logger = logging.getLogger("vfs_bot.captcha")


class CaptchaSolver:
    """
    Универсальный обёртка над 2Captcha / Anti-Captcha API.
    """

    def __init__(self, api_key: str, service: str = "2captcha"):
        self.api_key = api_key
        self.service = service.lower()

        if self.service == "2captcha":
            self.base = "http://2captcha.com"
        elif self.service == "anticaptcha":
            self.base = "https://api.anti-captcha.com"
        else:
            raise ValueError(f"Неизвестный сервис: {service}")

    # ── отправка задачи ───────────────────────────────────
    async def _submit(self, payload: dict) -> str:
        """Отправить задачу, вернуть task_id."""
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(f"{self.base}/in.php", data=payload)
            resp.raise_for_status()
            body = resp.text.strip()
            logger.info("Captcha submit → %s", body[:200])
            # 2Captcha: "OK|task_id"
            if "|" in body:
                return body.split("|")[1]
            # Anti-Captcha: {"requestId": 12345}
            return str(json.loads(body)["requestId"])

    # ── получение результата ──────────────────────────────
    async def _poll(self, task_id: str, timeout: int = 120) -> str:
        """Ждать решения, вернуть captchaResponse."""
        deadline = asyncio.get_running_loop().time() + timeout
        while asyncio.get_running_loop().time() < deadline:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.get(
                    f"{self.base}/res.php",
                    params={"key": self.api_key, "id": task_id},
                )
                body = resp.text.strip()
                if body == "CAPCHA_NOT_READY":
                    await asyncio.sleep(5)
                    continue
                logger.info("Captcha solved: %s…", body[:80])
                if "|" in body:
                    return body.split("|", 1)[1]
                return json.loads(body)["solution"]["gRecaptchaResponse"]
        raise TimeoutError("Капча не решена за отведённое время")

    # ── публичные методы ──────────────────────────────────
    async def solve_recaptcha_v2(
        self, sitekey: str, page_url: str,
    ) -> str:
        payload = {
            "key": self.api_key,
            "method": "userrecaptcha",
            "googlekey": sitekey,
            "pageurl": page_url,
            "json": 0,
        }
        task_id = await self._submit(payload)
        return await self._poll(task_id)

    async def solve_recaptcha_v3(
        self, sitekey: str, page_url: str, action: str = "",
    ) -> str:
        payload = {
            "key": self.api_key,
            "method": "userrecaptcha",
            "googlekey": sitekey,
            "pageurl": page_url,
            "action": action,
            "json": 0,
        }
        task_id = await self._submit(payload)
        return await self._poll(task_id)

    async def solve_hcaptcha(
        self, sitekey: str, page_url: str,
    ) -> str:
        payload = {
            "key": self.api_key,
            "method": "hcaptcha",
            "sitekey": sitekey,
            "pageurl": page_url,
            "json": 0,
        }
        task_id = await self._submit(payload)
        return await self._poll(task_id)
