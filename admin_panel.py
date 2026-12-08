"""
admin_panel.py — Веб-интерфейс админ-панели для управления клиентами и настройками.
"""

import os
import sqlite3
from pathlib import Path

from flask import Flask, flash, redirect, render_template, request, url_for

from database import Database

BASE_DIR = Path(__file__).resolve().parent

app = Flask(__name__)
app.secret_key = os.environ.get("ADMIN_SECRET_KEY", "vfs-admin-local-key")
db = Database(BASE_DIR / "data" / "vfs_bot.db")

CAPTCHA_SERVICES = {"2captcha", "anticaptcha"}


def _clients_by_status(status: str):
    clients = db.get_all_clients(active_only=False)
    if status == "active":
        return [client for client in clients if client["is_active"]]
    if status == "inactive":
        return [client for client in clients if not client["is_active"]]
    return clients


def _clean(value: str) -> str:
    return (value or "").strip()


def _form_client(source, client_id=None, username=""):
    is_active = source.get("is_active", "1")
    if isinstance(is_active, bool):
        is_active = 1 if is_active else 0
    elif str(is_active) not in {"0", "1"}:
        is_active = 1
    else:
        is_active = int(is_active)
    return {
        "id": client_id,
        "username": _clean(source.get("username", username)),
        "name": _clean(source.get("name", "")),
        "email": _clean(source.get("email", "")),
        "phone": _clean(source.get("phone", "")),
        "passport_number": _clean(source.get("passport_number", "")),
        "is_active": is_active,
    }


def _read_number(name: str, min_value: float, max_value: float, as_int: bool = False):
    raw = _clean(request.form.get(name, ""))
    try:
        value = float(raw.replace(",", "."))
    except ValueError:
        return None
    if value < min_value or value > max_value:
        return None
    if as_int:
        return str(int(value))
    return f"{value:.1f}"


@app.route("/")
def admin_index():
    stats = db.get_stats()
    clients = db.get_all_clients(active_only=False)[:8]
    return render_template(
        "admin.html",
        clients=clients,
        settings=stats["settings"],
        stats=stats,
    )


@app.route("/clients")
def clients_list():
    status = request.args.get("status", "all")
    if status not in {"all", "active", "inactive"}:
        status = "all"
    return render_template(
        "clients.html",
        clients=_clients_by_status(status),
        status=status,
        total=len(db.get_all_clients(active_only=False)),
    )


@app.route("/clients/add", methods=["GET", "POST"])
def add_client():
    form = request.form if request.method == "POST" else {}
    if request.method == "POST":
        username = _clean(request.form.get("username", ""))
        password = request.form.get("password", "")
        if not username or not password:
            flash("Укажите логин и пароль.", "error")
        elif db.get_client_by_username(username):
            flash("Клиент с таким логином уже есть.", "error")
        else:
            try:
                db.add_client(
                    username=username,
                    password=password,
                    name=_clean(request.form.get("name", "")),
                    email=_clean(request.form.get("email", "")),
                    phone=_clean(request.form.get("phone", "")),
                    passport_number=_clean(request.form.get("passport_number", "")),
                )
            except sqlite3.IntegrityError:
                flash("Клиент с таким логином уже есть.", "error")
            else:
                flash("Клиент добавлен.", "success")
                return redirect(url_for("clients_list"))
    return render_template("add_client.html", form=form)


@app.route("/clients/<int:client_id>/edit", methods=["GET", "POST"])
def edit_client(client_id):
    client = db.get_client(client_id)
    if not client:
        flash("Клиент не найден.", "error")
        return redirect(url_for("clients_list"))

    if request.method == "POST":
        updated = _form_client(request.form, client_id, client["username"])
        if not updated["username"]:
            flash("Логин не может быть пустым.", "error")
            return render_template("edit_client.html", client=updated)

        existing = db.get_client_by_username(updated["username"])
        if existing and existing["id"] != client_id:
            flash("Клиент с таким логином уже есть.", "error")
            return render_template("edit_client.html", client=updated)

        password = request.form.get("password", "")
        fields = {
            "username": updated["username"],
            "name": updated["name"],
            "email": updated["email"],
            "phone": updated["phone"],
            "passport_number": updated["passport_number"],
            "is_active": bool(updated["is_active"]),
        }
        if password:
            fields["password"] = password

        db.update_client(client_id, **fields)
        flash("Изменения сохранены.", "success")
        return redirect(url_for("clients_list"))

    return render_template("edit_client.html", client=client)


@app.route("/clients/<int:client_id>/delete", methods=["POST"])
def delete_client(client_id):
    if db.delete_client(client_id):
        flash("Клиент удалён.", "success")
    else:
        flash("Клиент не найден.", "error")
    return redirect(url_for("clients_list"))


@app.route("/settings", methods=["GET", "POST"])
def settings_page():
    settings = db.get_all_settings()
    if request.method == "GET":
        return render_template("settings.html", settings=settings)

    captcha_service = request.form.get("captcha_service", "2captcha")
    headless = request.form.get("headless", "true")
    poll_min = _read_number("poll_interval_min", 0.5, 10)
    poll_max = _read_number("poll_interval_max", 0.5, 10)
    max_retries = _read_number("max_retries", 1, 20, as_int=True)
    retry_delay = _read_number("retry_base_delay", 1, 30)

    posted = dict(settings)
    posted.update(
        {
            "captcha_service": captcha_service,
            "headless": headless,
            "poll_interval_min": request.form.get("poll_interval_min", ""),
            "poll_interval_max": request.form.get("poll_interval_max", ""),
            "max_retries": request.form.get("max_retries", ""),
            "retry_base_delay": request.form.get("retry_base_delay", ""),
            "captcha_api_key": request.form.get("captcha_api_key", ""),
        }
    )

    if captcha_service not in CAPTCHA_SERVICES or headless not in {"true", "false"}:
        flash("Проверьте выбранные значения.", "error")
        return render_template("settings.html", settings=posted)
    if None in {poll_min, poll_max, max_retries, retry_delay}:
        flash("Числовые поля заполнены неверно.", "error")
        return render_template("settings.html", settings=posted)
    if float(poll_min) > float(poll_max):
        flash("Минимальная пауза не может быть больше максимальной.", "error")
        return render_template("settings.html", settings=posted)

    db.set_setting("captcha_service", captcha_service, "Сервис для решения капчи")
    api_key = request.form.get("captcha_api_key", "")
    if api_key:
        db.set_setting("captcha_api_key", api_key, "API ключ для решения капчи")
    db.set_setting("headless", headless, "Режим headless браузера")
    db.set_setting("poll_interval_min", poll_min, "Минимальная пауза между проверками")
    db.set_setting("poll_interval_max", poll_max, "Максимальная пауза между проверками")
    db.set_setting("max_retries", max_retries, "Максимальное количество попыток")
    db.set_setting("retry_base_delay", retry_delay, "Базовая задержка между повторами")

    flash("Настройки сохранены.", "success")
    return redirect(url_for("settings_page"))


@app.route("/settings/update", methods=["POST"])
def update_settings():
    return settings_page()


@app.errorhandler(404)
def page_not_found(_error):
    return render_template(
        "error.html",
        title="Страница не найдена",
        message="Такого адреса нет. Вернитесь к списку клиентов или на главную.",
    ), 404


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
