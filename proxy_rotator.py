"""
proxy_rotator.py — Пул прокси с ротацией и health-check.
Каждая новая сессия получает СВОЙ прокси, чтобы сбросить
cookies / localStorage / TLS-фингерпринт на уровне IP.
"""

import random
import logging
from pathlib import Path
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger("vfs_bot.proxy")


@dataclass
class Proxy:
    """Один прокси-сервер."""
    scheme: str
    host: str
    port: int
    username: Optional[str] = None
    password: Optional[str] = None

    @property
    def url(self) -> str:
        """Формат для Playwright."""
        auth = ""
        if self.username:
            auth = f"{self.username}:{self.password}@"
        return f"{self.scheme}://{auth}{self.host}:{self.port}"

    @property
    def label(self) -> str:
        """Человекочитаемая метка для логов (без пароля)."""
        auth = f"{self.username}@" if self.username else ""
        return f"{auth}{self.host}:{self.port}"


class ProxyRotator:
    """
    Загружает прокси из файла и выдаёт случайный при каждом вызове.
    Поддерживает исключение мёртвых прокси из пула.
    """

    def __init__(self, proxies_file: Path):
        self._pool: list[Proxy] = []
        self._dead: set[str] = set()
        self._load(proxies_file)

    def _load(self, path: Path) -> None:
        if not path.exists():
            logger.warning("Прокси-файл %s не найден — работа без прокси", path)
            return

        for line_num, raw in enumerate(path.read_text().strip().splitlines(), 1):
            raw = raw.strip()
            if not raw or raw.startswith("#"):
                continue
            try:
                proxy = self._parse(raw)
                self._pool.append(proxy)
            except Exception:
                logger.warning("Не удалось распарсить строку %d: %s", line_num, raw[:80])

        logger.info("Загружено %d прокси", len(self._pool))

    @staticmethod
    def _parse(line: str) -> Proxy:
        """
        Форматы:
          1.2.3.4:8080
          user:pass@1.2.3.4:8080
          socks5://user:pass@1.2.3.4:1080
        """
        scheme = "http"
        if "://" in line:
            scheme, line = line.split("://", 1)

        username = password = None
        if "@" in line:
            auth, hostport = line.rsplit("@", 1)
            if ":" in auth:
                username, password = auth.split(":", 1)
            else:
                username = auth
            host, port = hostport.rsplit(":", 1)
        else:
            host, port = line.rsplit(":", 1)

        return Proxy(scheme=scheme, host=host, port=int(port),
                     username=username, password=password)

    def get(self) -> Optional[Proxy]:
        """Вернуть случайный живой прокси или None."""
        alive = [p for p in self._pool if p.label not in self._dead]
        if not alive:
            logger.warning("Все прокси помечены мёртвыми — fallback без прокси")
            return None
        return random.choice(alive)

    def mark_dead(self, proxy: Proxy) -> None:
        self._dead.add(proxy.label)
        logger.warning("Прокси %s помечен мёртвым", proxy.label)

    def reset(self) -> None:
        self._dead.clear()
        logger.info("Список мёртвых прокси сброшен")

    @property
    def size(self) -> int:
        return len(self._pool) - len(self._dead)
