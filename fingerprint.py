"""
fingerprint.py — Генерация уникального browser fingerprint на сессию.

Цель: каждый новый Playwright-контекст выглядит как новый пользователь:
  - случайный User-Agent (реалистичный набор Chrome)
  - случайное разрешение экрана
  - случайный timezone, locale, hardwareConcurrency
  - WebGL vendor/renderer подменяются через init script
"""

import random
import logging
from dataclasses import dataclass, field

logger = logging.getLogger("vfs_bot.fp")

_USER_AGENTS: list[str] = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
]

_VIEWPORTS: list[tuple[int, int]] = [
    (1920, 1080), (1366, 768), (1440, 900), (1536, 864),
    (1680, 1050), (1920, 1200), (2560, 1440), (1280, 720),
]

_TIMEZONES = [
    ("Europe/Moscow", "ru-RU"),
    ("Europe/Moscow", "ru-RU"),
    ("Europe/Moscow", "en-US"),
    ("Europe/Kyiv", "uk-UA"),
    ("Asia/Almaty", "ru-RU"),
]

_WEBGL_SHIM = """
(() => {
    const getParameter = WebGLRenderingContext.prototype.getParameter;
    WebGLRenderingContext.prototype.getParameter = function(p) {
        if (p === 37445) return "Google Inc. (NVIDIA)";
        if (p === 37446) return "ANGLE (NVIDIA, NVIDIA GeForce RTX 3060 Direct3D11 vs_5_0 ps_5_0, D3D11)";
        return getParameter.call(this, p);
    };
})();
"""

_WEBDRIVER_SHIM = """
Object.defineProperty(navigator, "webdriver", { get: () => undefined });
"""


@dataclass
class Fingerprint:
    """Собранный fingerprint для одной сессии."""
    user_agent: str = ""
    viewport_width: int = 1920
    viewport_height: int = 1080
    timezone: str = "Europe/Moscow"
    locale: str = "ru-RU"
    hardware_concurrency: int = 8
    device_memory: int = 8
    init_scripts: list[str] = field(default_factory=list)

    @classmethod
    def generate(cls) -> "Fingerprint":
        """Создать случайный fingerprint."""
        tz, loc = random.choice(_TIMEZONES)
        w, h = random.choice(_VIEWPORTS)

        fp = cls(
            user_agent=random.choice(_USER_AGENTS),
            viewport_width=w,
            viewport_height=h,
            timezone=tz,
            locale=loc,
            hardware_concurrency=random.choice([4, 8, 12, 16]),
            device_memory=random.choice([4, 8, 16]),
        )
        fp.init_scripts = [_WEBDRIVER_SHIM, _WEBGL_SHIM]
        logger.debug(
            "Fingerprint: UA=%s… viewport=%dx%d tz=%s",
            fp.user_agent[:40], w, h, tz,
        )
        return fp
