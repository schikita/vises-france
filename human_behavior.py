"""
human_behavior.py — Эмуляция поведения реального пользователя.

Кривые Безье для движения мыши, случайные паузы,
скролл, микро-движения — всё это снижает роботный скоринг
Akamai / Cloudflare Bot Manager.
"""

import random
import asyncio
import logging
from typing import Optional

from playwright.async_api import Page, ElementHandle

logger = logging.getLogger("vfs_bot.human")


def _bezier(p0, p1, p2, p3, t):
    """Кубическая кривая Безье в 2D."""
    u = 1 - t
    return (
        u**3 * p0[0] + 3 * u**2 * t * p1[0] + 3 * u * t**2 * p2[0] + t**3 * p3[0],
        u**3 * p0[1] + 3 * u**2 * t * p1[1] + 3 * u * t**2 * p2[1] + t**3 * p3[1],
    )


def _control_points(x0, y0, x1, y1) -> tuple:
    """Случайные контрольные точки для дрожащей траектории."""
    dx = x1 - x0
    dy = y1 - y0
    return (
        (x0 + random.uniform(-dx * 0.3, dx * 0.3),
         y0 + random.uniform(-dy * 0.3, dy * 0.3)),
        (x1 + random.uniform(-dx * 0.3, dx * 0.3),
         y1 + random.uniform(-dy * 0.3, dy * 0.3)),
    )


async def human_pause(min_s: float = 0.3, max_s: float = 1.5) -> None:
    """Случайная пауза — имитация чтения / размышления."""
    await asyncio.sleep(random.uniform(min_s, max_s))


async def human_move_mouse(
    page: Page,
    x0: float = 0, y0: float = 0,
    x1: float = 500, y1: float = 300,
    steps: int = 30,
) -> None:
    """Переместить мышь по кривой Безье."""
    c1, c2 = _control_points(x0, y0, x1, y1)
    for i in range(steps + 1):
        t = i / steps
        t_ease = t * t * (3 - 2 * t)
        bx, by = _bezier((x0, y0), c1, c2, (x1, y1), t_ease)
        await page.mouse.move(bx, by, steps=1)
        await asyncio.sleep(random.uniform(0.008, 0.03))


async def human_click(page: Page, x: float, y: float) -> None:
    """Клик с дрожащей траекторией."""
    await human_move_mouse(page, 0, 0, x, y, steps=random.randint(15, 35))
    await asyncio.sleep(random.uniform(0.05, 0.15))
    await page.mouse.click(x, y)


async def human_type(page: Page, selector: str, text: str) -> None:
    """
    Печать в поле с случайной скоростью и редкими опечатками.
    """
    el = await page.wait_for_selector(selector, timeout=15_000)
    await el.click()
    await asyncio.sleep(random.uniform(0.1, 0.3))

    for ch in text:
        if random.random() < 0.05:
            typo = random.choice("abcdefghijklmnopqrstuvwxyz")
            await page.keyboard.type(typo)
            await asyncio.sleep(random.uniform(0.05, 0.15))
            await page.keyboard.press("Backspace")
            await asyncio.sleep(random.uniform(0.05, 0.12))

        await page.keyboard.type(ch)
        await asyncio.sleep(random.uniform(0.04, 0.18))

    logger.debug("Введено в %s: %d символов", selector, len(text))


async def human_scroll(page: Page, distance: int = 400) -> None:
    """Плавный скролл с рывками."""
    remaining = distance
    while remaining > 0:
        step = random.randint(60, 180)
        await page.mouse.wheel(0, step)
        remaining -= step
        await asyncio.sleep(random.uniform(0.05, 0.2))


async def human_idle(page: Page, duration: float = 2.0) -> None:
    """
    Просто сидим на странице: микро-движения мыши,
    случайный скролл на 20-50px.
    """
    await asyncio.sleep(random.uniform(0.5, 1.0))
    await human_move_mouse(
        page,
        random.uniform(200, 800), random.uniform(100, 400),
        random.uniform(200, 800), random.uniform(100, 400),
        steps=10,
    )
    await human_scroll(page, random.randint(20, 60))
    await asyncio.sleep(duration)


async def human_before_submit(page: Page) -> None:
    """
    Комплексная подготовка перед submit:
    скролл, пауза, микро-движения — имитация того,
    что человек перечитывает форму.
    """
    await human_scroll(page, random.randint(100, 300))
    await human_pause(0.8, 2.0)
    await human_idle(page, random.uniform(1.0, 2.5))
