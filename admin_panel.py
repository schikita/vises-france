"""
admin_panel.py — Веб-интерфейс админ-панели для управления клиентами и настройками VFS Bot.

Использует Flask для создания простого веб-интерфейса.
"""

from flask import Flask, render_template, request, jsonify, redirect, url_for
from database import Database
import json

app = Flask(__name__)
db = Database()


# ── Страницы админ-панели ─────────────────────────────────────────────

@app.route('/')
def admin_index():
    """Главная страница админ-панели."""
    clients = db.get_all_clients()
    settings = db.get_all_settings()
    return render_template('admin.html', clients=clients, settings=settings)


@app.route('/clients')
def clients_list():
    """Список всех клиентов."""
    clients = db.get_all_clients()
    return render_template('clients.html', clients=clients)


@app.route('/clients/add', methods=['GET', 'POST'])
def add_client():
    """Добавление нового клиента."""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        name = request.form.get('name', '')
        email = request.form.get('email', '')
        phone = request.form.get('phone', '')
        passport_number = request.form.get('passport_number', '')

        if username and password:
            client_id = db.add_client(
                username=username,
                password=password,
                name=name,
                email=email,
                phone=phone,
                passport_number=passport_number
            )
            return redirect(url_for('clients_list'))
    
    return render_template('add_client.html')


@app.route('/clients/<int:client_id>/edit', methods=['GET', 'POST'])
def edit_client(client_id):
    """Редактирование клиента."""
    client = db.get_client(client_id)
    if not client:
        return "Клиент не найден", 404

    if request.method == 'POST':
        name = request.form.get('name', '')
        email = request.form.get('email', '')
        phone = request.form.get('phone', '')
        passport_number = request.form.get('passport_number', '')
        is_active = request.form.get('is_active', '1') == '1'

        db.update_client(
            client_id=client_id,
            name=name,
            email=email,
            phone=phone,
            passport_number=passport_number,
            is_active=is_active
        )
        return redirect(url_for('clients_list'))

    return render_template('edit_client.html', client=client)


@app.route('/clients/<int:client_id>/delete', methods=['POST'])
def delete_client(client_id):
    """Удаление клиента."""
    db.delete_client(client_id)
    return redirect(url_for('clients_list'))


@app.route('/settings')
def settings_page():
    """Страница настроек."""
    settings = db.get_all_settings()
    return render_template('settings.html', settings=settings)


@app.route('/settings/update', methods=['POST'])
def update_settings():
    """Обновление настроек."""
    captcha_service = request.form.get('captcha_service', '2captcha')
    captcha_api_key = request.form.get('captcha_api_key', '')
    headless = request.form.get('headless', 'true')
    poll_interval_min = request.form.get('poll_interval_min', '2.0')
    poll_interval_max = request.form.get('poll_interval_max', '5.0')
    max_retries = request.form.get('max_retries', '8')
    retry_base_delay = request.form.get('retry_base_delay', '3.0')

    db.set_setting('captcha_service', captcha_service, 'Сервис для решения капчи')
    db.set_setting('captcha_api_key', captcha_api_key, 'API ключ для решения капчи')
    db.set_setting('headless', headless, 'Режим headless браузера')
    db.set_setting('poll_interval_min', poll_interval_min, 'Минимальная пауза между проверками')
    db.set_setting('poll_interval_max', poll_interval_max, 'Максимальная пауза между проверками')
    db.set_setting('max_retries', max_retries, 'Максимальное количество попыток')
    db.set_setting('retry_base_delay', retry_base_delay, 'Базовая задержка между повторами')

    return redirect(url_for('settings_page'))


@app.route('/api/clients')
def api_clients():
    """API для получения списка клиентов (для AJAX)."""
    clients = db.get_all_clients()
    return jsonify(clients)


@app.route('/api/clients/search')
def api_search_clients():
    """API для поиска клиентов."""
    query = request.args.get('q', '')
    clients = db.search_clients(query)
    return jsonify(clients)


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
