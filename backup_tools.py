"""Створення копій бази та відновлення з копії."""
import sqlite3
from datetime import datetime

import auto_add
import db

FOLDER = db.BASE_DIR / "backups"


def list_backups():
    """Файли копій, найновіші перші."""
    if not FOLDER.exists():
        return []
    return sorted(FOLDER.glob("*.db"), key=lambda p: p.stat().st_mtime,
                  reverse=True)


def create_manual():
    """Ручна копія. Очищення старих копій її не чіпає."""
    FOLDER.mkdir(exist_ok=True)
    target = FOLDER / f"miltech_manual_{datetime.now():%Y-%m-%d_%H%M%S}.db"
    src, dst = db.get_connection(), sqlite3.connect(target)
    src.backup(dst)
    src.close()
    dst.close()
    return target


def restore(path):
    """Замінює поточну базу копією. Повертає (успіх, повідомлення)."""
    # Спершу читаємо копію в пам'ять: нижче очищення старих копій
    # може видалити саме цей файл
    memory = sqlite3.connect(":memory:")
    try:
        source = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)
        try:
            source.backup(memory)
        finally:
            source.close()
        healthy = memory.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        table = memory.execute(
            "SELECT 1 FROM sqlite_master WHERE name = 'equipment'").fetchone()
        if not healthy or not table:
            return False, "Файл пошкоджений або це не база MILTECH AI."

        auto_add.backup()  # щоб відновлення можна було скасувати
        target = db.get_connection()
        try:
            memory.backup(target)
        finally:
            target.close()
    except sqlite3.Error as error:
        return False, f"Не вдалося відновити: {error}"
    finally:
        memory.close()
    db.init_db()  # додає поля, яких могло не бути в старій копії
    return True, f"Базу відновлено з {path.name}."
