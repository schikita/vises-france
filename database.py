"""
database.py — работа с базой данных клиентов VFS Bot.

Использует SQLite для хранения:
- Клиентов (логин/пароль)
- Настроек (капча, прокси и т.д.)
- Истории бронирований
"""

import sqlite3
import json
from pathlib import Path
from typing import Optional, List, Dict, Any
from contextlib import contextmanager

# Путь к базе данных
DB_PATH = Path("data/vfs_bot.db")


class Database:
    """Менеджер базы данных для VFS Bot."""

    def __init__(self, db_path: str = None):
        self.db_path = Path(db_path) if db_path else DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self) -> None:
        """Инициализация базы данных."""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            # Таблица клиентов
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS clients (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    password TEXT NOT NULL,
                    name TEXT DEFAULT '',
                    email TEXT DEFAULT '',
                    phone TEXT DEFAULT '',
                    passport_number TEXT DEFAULT '',
                    is_active BOOLEAN DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Таблица настроек
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    description TEXT DEFAULT '',
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Таблица истории бронирований
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS bookings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    client_id INTEGER,
                    status TEXT DEFAULT 'pending',
                    screenshot_path TEXT DEFAULT '',
                    booking_details TEXT DEFAULT '{}',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (client_id) REFERENCES clients(id)
                )
            """)

            # Инициализация настроек по умолчанию
            cursor.execute("""
                INSERT OR IGNORE INTO settings (key, value, description)
                VALUES 
                    ('captcha_service', '2captcha', 'Сервис для решения капчи'),
                    ('captcha_api_key', '', 'API ключ для решения капчи'),
                    ('headless', 'true', 'Режим headless браузера'),
                    ('poll_interval_min', '2.0', 'Минимальная пауза между проверками'),
                    ('poll_interval_max', '5.0', 'Максимальная пауза между проверками'),
                    ('max_retries', '8', 'Максимальное количество попыток'),
                    ('retry_base_delay', '3.0', 'Базовая задержка между повторами')
            """)

            conn.commit()

    @contextmanager
    def _get_connection(self):
        """Контекстный менеджер для подключения к БД."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    # --- Методы для работы с клиентами ---

    def add_client(self, username: str, password: str, name: str = "", 
                   email: str = "", phone: str = "", passport_number: str = "") -> int:
        """Добавить нового клиента."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO clients (username, password, name, email, phone, passport_number)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (username, password, name, email, phone, passport_number))
            conn.commit()
            return cursor.lastrowid

    def get_client(self, client_id: int) -> Optional[Dict[str, Any]]:
        """Получить клиента по ID."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM clients WHERE id = ?", (client_id,))
            row = cursor.fetchone()
            if row:
                return dict(row)
            return None

    def get_client_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        """Получить клиента по логину."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM clients WHERE username = ?", (username,))
            row = cursor.fetchone()
            if row:
                return dict(row)
            return None

    def update_client(self, client_id: int, **kwargs) -> bool:
        """Обновить данные клиента."""
        allowed_fields = {
            'username', 'password', 'name', 'email', 'phone',
            'passport_number', 'is_active',
        }
        updates = {k: v for k, v in kwargs.items() if k in allowed_fields}
        
        if not updates:
            return False

        with self._get_connection() as conn:
            cursor = conn.cursor()
            set_clause = ", ".join(f"{key} = ?" for key in updates.keys())
            values = list(updates.values()) + [client_id]
            cursor.execute(f"""
                UPDATE clients 
                SET {set_clause}, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, values)
            conn.commit()
            return cursor.rowcount > 0

    def delete_client(self, client_id: int) -> bool:
        """Удалить клиента."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM clients WHERE id = ?", (client_id,))
            conn.commit()
            return cursor.rowcount > 0

    def get_all_clients(self, active_only: bool = True) -> List[Dict[str, Any]]:
        """Получить всех клиентов."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            if active_only:
                cursor.execute("SELECT * FROM clients WHERE is_active = 1 ORDER BY name")
            else:
                cursor.execute("SELECT * FROM clients ORDER BY name")
            return [dict(row) for row in cursor.fetchall()]

    def search_clients(self, query: str) -> List[Dict[str, Any]]:
        """Поиск клиентов по имени, email или телефону."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM clients 
                WHERE name LIKE ? OR email LIKE ? OR phone LIKE ?
                   OR username LIKE ? OR passport_number LIKE ?
                ORDER BY name
            """, (f"%{query}%", f"%{query}%", f"%{query}%", f"%{query}%", f"%{query}%"))
            return [dict(row) for row in cursor.fetchall()]

    # --- Методы для работы с настройками ---

    def get_setting(self, key: str) -> Optional[str]:
        """Получить настройку по ключу."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT value FROM settings WHERE key = ?", (key,))
            row = cursor.fetchone()
            return row['value'] if row else None

    def set_setting(self, key: str, value: str, description: str = "") -> bool:
        """Установить настройку."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO settings (key, value, description)
                VALUES (?, ?, ?)
            """, (key, value, description))
            conn.commit()
            return True

    def get_all_settings(self) -> Dict[str, str]:
        """Получить все настройки."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT key, value FROM settings")
            return {row['key']: row['value'] for row in cursor.fetchall()}

    def get_stats(self) -> dict:
        """Получение статистики для админ-панели."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Общее количество клиентов
            cursor.execute('SELECT COUNT(*) as count FROM clients')
            total_clients = cursor.fetchone()['count']

            # Активные клиенты
            cursor.execute('SELECT COUNT(*) as count FROM clients WHERE is_active = 1')
            active_clients = cursor.fetchone()['count']

            # Всего бронирований
            cursor.execute('SELECT COUNT(*) as count FROM bookings')
            total_bookings = cursor.fetchone()['count']

            # Бронирования по статусам
            cursor.execute('''
                SELECT status, COUNT(*) as count 
                FROM bookings 
                GROUP BY status
            ''')
            bookings_by_status = {row['status']: row['count'] for row in cursor.fetchall()}

            # Настройки
            cursor.execute('SELECT key, value FROM settings')
            settings = {row['key']: row['value'] for row in cursor.fetchall()}

            return {
                'total_clients': total_clients,
                'active_clients': active_clients,
                'total_bookings': total_bookings,
                'bookings_by_status': bookings_by_status,
                'settings': settings
            }

    # --- Методы для работы с бронированиями ---

    def add_booking(self, client_id: int, status: str = "pending", 
                    screenshot_path: str = "", booking_details: dict = None) -> int:
        """Добавить запись о бронировании."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO bookings (client_id, status, screenshot_path, booking_details)
                VALUES (?, ?, ?, ?)
            """, (client_id, status, screenshot_path, json.dumps(booking_details or {})))
            conn.commit()
            return cursor.lastrowid

    def get_booking(self, booking_id: int) -> Optional[Dict[str, Any]]:
        """Получить бронирование по ID."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM bookings WHERE id = ?", (booking_id,))
            row = cursor.fetchone()
            if row:
                result = dict(row)
                result['booking_details'] = json.loads(result['booking_details'])
                return result
            return None

    def get_client_bookings(self, client_id: int) -> List[Dict[str, Any]]:
        """Получить все бронирования клиента."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM bookings 
                WHERE client_id = ? 
                ORDER BY created_at DESC
            """, (client_id,))
            bookings = []
            for row in cursor.fetchall():
                booking = dict(row)
                booking['booking_details'] = json.loads(booking['booking_details'])
                bookings.append(booking)
            return bookings

    def update_booking_status(self, booking_id: int, status: str) -> bool:
        """Обновить статус бронирования."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE bookings 
                SET status = ? 
                WHERE id = ?
            """, (status, booking_id))
            conn.commit()
            return cursor.rowcount > 0


# Глобальный экземпляр базы данных
db = Database()
