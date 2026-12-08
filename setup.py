"""
setup.py — Скрипт для быстрой настройки VFS Bot.

Создает тестового клиента и настраивает базовые параметры.
"""

from database import db
import logging

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("setup")


def setup_test_client():
    """Создание тестового клиента."""
    log.info("Создание тестового клиента...")
    
    # Проверяем, есть ли уже тестовый клиент
    existing = db.get_client_by_username("test@example.com")
    if existing:
        log.info(f"Тестовый клиент уже существует (ID: {existing['id']})")
        return existing['id']
    
    # Создаем тестового клиента
    client_id = db.add_client(
        username="test@example.com",
        password="test123",
        name="Тестовый Иванов",
        email="test@example.com",
        phone="+7 (999) 123-45-67",
        passport_number="123456789"
    )
    
    log.info(f"Тестовый клиент создан! ID: {client_id}")
    return client_id


def setup_settings():
    """Настройка базовых параметров."""
    log.info("Настройка базовых параметров...")
    
    # Настройка капчи (замените на ваш API ключ)
    db.set_setting('captcha_api_key', '', 'API ключ для решения капчи')
    db.set_setting('captcha_service', '2captcha', 'Сервис для решения капчи')
    
    # Настройка пауз
    db.set_setting('poll_interval_min', '2.0', 'Минимальная пауза между проверками')
    db.set_setting('poll_interval_max', '5.0', 'Максимальная пауза между проверками')
    
    # Настройка retry
    db.set_setting('max_retries', '8', 'Максимальное количество попыток')
    db.set_setting('retry_base_delay', '3.0', 'Базовая задержка между повторами')
    
    # Headless режим
    db.set_setting('headless', 'true', 'Режим headless браузера')
    
    log.info("Настройки обновлены!")


def show_status():
    """Показ текущего состояния системы."""
    log.info("=" * 60)
    log.info("СТАТУС СИСТЕМЫ VFS BOT")
    log.info("=" * 60)
    
    # Статистика
    stats = db.get_stats()
    
    log.info(f"\n📊 Статистика:")
    log.info(f"   Активных клиентов: {stats['active_clients']}")
    log.info(f"   Всего клиентов: {stats['total_clients']}")
    log.info(f"   Всего бронирований: {stats['total_bookings']}")
    
    log.info(f"\n⚙️ Настройки:")
    for key, value in stats['settings'].items():
        log.info(f"   {key}: {value}")
    
    # Список клиентов
    clients = db.get_all_clients()
    log.info(f"\n👥 Клиенты ({len(clients)}):")
    for client in clients:
        log.info(f"   ID {client['id']}: {client['name'] or client['username']} ({client['username']})")
    
    log.info("=" * 60)


def main():
    """Основная функция настройки."""
    log.info("Запуск настройки VFS Bot...")
    
    # Настройка параметров
    setup_settings()
    
    # Создание тестового клиента
    client_id = setup_test_client()
    
    # Показ статуса
    show_status()
    
    log.info(f"\n✅ Настройка завершена!")
    log.info(f"   Запуск бота: python vfs_bot.py {client_id}")
    log.info(f"   Админ-панель: python admin_panel.py")


if __name__ == "__main__":
    main()
