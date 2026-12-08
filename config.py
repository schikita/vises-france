"""
config.py — Центральная конфигурация VFS Bot.
Все секреты, пути, таймауты и списки ресурсов собраны здесь.
Поддержка настроек из базы данных.
"""

import os
from pathlib import Path

# --- Пути ---
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "output"
OUTPUT_DIR.mkdir(exist_ok=True)

# --- VFS Global ---
VFS_BASE_URL = "https://visa.vfsglobal.com"
VFS_COUNTRY_PATH = "/rus/ru/fra"
VFS_LOGIN_URL = f"{VFS_BASE_URL}{VFS_COUNTRY_PATH}/login"
VFS_REGISTER_URL = f"{VFS_BASE_URL}{VFS_COUNTRY_PATH}/register"
VFS_BOOKING_URL = f"{VFS_BASE_URL}{VFS_COUNTRY_PATH}/book-appointment"

# --- Прокси ---
PROXIES_FILE = DATA_DIR / "proxies.txt"

# --- Капча ---
# Поддержка настроек из базы данных
from database import db

def get_setting_from_db(key, default=None):
    """Получение настройки из базы данных с fallback на значение по умолчанию."""
    try:
        value = db.get_setting(key)
        return value if value is not None else default
    except Exception:
        return default

CAPTCHA_SERVICE = get_setting_from_db('captcha_service', '2captcha')
CAPTCHA_API_KEY = get_setting_from_db('captcha_api_key', '')

# --- Telegram ---
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

# --- База данных ---
DB_PATH = DATA_DIR / "vfs_bot.db"

# --- Данные заявителя ---
APPLICANT_FILE = DATA_DIR / "applicant.json"

# --- Таймауты и retry ---
PAGE_LOAD_TIMEOUT = 60_000
NAV_TIMEOUT = 45_000
POLL_INTERVAL_MIN = float(get_setting_from_db('poll_interval_min', '2.0'))
POLL_INTERVAL_MAX = float(get_setting_from_db('poll_interval_max', '5.0'))
MAX_RETRIES = int(get_setting_from_db('max_retries', '8'))
RETRY_BASE_DELAY = float(get_setting_from_db('retry_base_delay', '3.0'))
CAPTCHA_WAIT_TIMEOUT = 120

# --- headless / headed ---
HEADLESS = get_setting_from_db('headless', 'true').lower() == 'true'

# --- Логирование ---
import logging

_logger_initialized = False

def setup_logging(level: int = logging.INFO) -> None:
    global _logger_initialized
    if _logger_initialized:
        return
    _logger_initialized = True
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

logger = logging.getLogger("vfs_bot")

# Данные заявителя (для обратной совместимости)
APPLICANT_FILE = DATA_DIR / "applicant.json"

# Таймауты и retry (для обратной совместимости)
PAGE_LOAD_TIMEOUT = 60_000
NAV_TIMEOUT = 45_000
POLL_INTERVAL_MIN = 2.0
POLL_INTERVAL_MAX = 5.0
MAX_RETRIES = 8
RETRY_BASE_DELAY = 3.0
CAPTCHA_WAIT_TIMEOUT = 120

# headless / headed (для обратной совместимости)
HEADLESS = os.getenv("VFS_HEADLESS", "true").lower() == "true"

# Логирование (для обратной совместимости)
import logging

_logger_initialized = False

def setup_logging(level: int = logging.INFO) -> None:
    global _logger_initialized
    if _logger_initialized:
        return
    _logger_initialized = True
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

logger = logging.getLogger("vfs_bot")

# Данные из config для обратной совместимости
VFS_USERNAME = os.getenv("VFS_USERNAME", "")
VFS_PASSWORD = os.getenv("VFS_PASSWORD", "")
