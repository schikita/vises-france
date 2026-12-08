"""retry.py — retry/backoff и корректная обработка сетевых сбоев.

Не обходит антибот-защиту. При challenge скрипт ждёт ручного действия
пользователя и завершает попытку, если challenge не пройден.
"""

import asyncio
import functools
import random
from collections.abc import Awaitable, Callable
from typing import Any, ParamSpec, TypeVar

from playwright.async_api import Error as PlaywrightError, TimeoutError as PlaywrightTimeout

P = ParamSpec("P")
R = TypeVar("R")

RETRYABLE_STATUS = {429, 502, 503, 504}
CHALLENGE_MARKERS = (
    "checking your browser",
    "just a moment",
    "verify you are human",
    "cf-chl-",
    "_abck",
)


class ChallengeRequired(RuntimeError):
    """Нужно ручное прохождение проверки; автоматический обход запрещён."""


def is_challenge(html: str) -> bool:
    text = html.lower()
    return any(marker in text for marker in CHALLENGE_MARKERS)


def is_retryable_response(status: int) -> bool:
    return status in RETRYABLE_STATUS


def exponential_backoff(
    max_retries: int = 8,
    base_delay: float = 3.0,
    max_delay: float = 120.0,
    exceptions: tuple[type[Exception], ...] = (
        PlaywrightTimeout,
        PlaywrightError,
        TimeoutError,
        ConnectionError,
    ),
) -> Callable[[Callable[P, Awaitable[R]]], Callable[P, Awaitable[R]]]:
    """Повторяет async-функцию с экспоненциальной задержкой и jitter."""
    if max_retries < 1:
        raise ValueError("max_retries должен быть >= 1")
    if base_delay <= 0 or max_delay < base_delay:
        raise ValueError("Некорректные задержки")

    def decorator(fn: Callable[P, Awaitable[R]]) -> Callable[P, Awaitable[R]]:
        @functools.wraps(fn)
        async def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            for attempt in range(1, max_retries + 1):
                try:
                    return await fn(*args, **kwargs)
                except exceptions:
                    if attempt == max_retries:
                        raise
                    delay = min(base_delay * 2 ** (attempt - 1), max_delay)
                    delay += random.uniform(0, base_delay / 2)
                    await asyncio.sleep(delay)
            raise AssertionError("unreachable")

        return wrapper

    return decorator


async def goto_with_retry(
    page: Any,
    url: str,
    *,
    max_retries: int = 4,
    timeout_ms: int = 45_000,
) -> None:
    """Загружает страницу; challenge не обходится, а передаётся пользователю."""
    for attempt in range(1, max_retries + 1):
        response = None
        try:
            response = await page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
            if response is not None and is_retryable_response(response.status):
                if attempt == max_retries:
                    raise RuntimeError(f"HTTP {response.status} после {max_retries} попыток")
                await asyncio.sleep(min(3.0 * 2 ** (attempt - 1), 60.0))
                continue

            html = await page.content()
            if is_challenge(html):
                raise ChallengeRequired(
                    "Обнаружена проверка браузера/капча. "
                    "Пройдите её вручную в открытом браузере и перезапустите задачу."
                )
            return
        except ChallengeRequired:
            raise
        except (PlaywrightTimeout, PlaywrightError):
            if attempt == max_retries:
                raise
            await asyncio.sleep(min(3.0 * 2 ** (attempt - 1), 60.0))


async def wait_for_manual_challenge(page: Any, timeout_s: float = 300.0) -> None:
    """Ждёт ручного прохождения challenge без чтения токенов или подмены форм."""
    deadline = asyncio.get_running_loop().time() + timeout_s
    while asyncio.get_running_loop().time() < deadline:
        html = await page.content()
        if not is_challenge(html):
            return
        await asyncio.sleep(2.0)
    raise PlaywrightTimeout("Challenge не пройден вручную за отведённое время")
