"""Видаляє всю техніку однієї категорії (перед цим робить копію бази).

Приклад: python delete_category.py "Боєприпаси"
"""
import sys

import auto_add
import db

name = sys.argv[1] if len(sys.argv) > 1 else ""
items = [i for i in db.get_equipment() if i["category_name"] == name]

if not items:
    print("Записів не знайдено. Перевірте назву категорії.")
    sys.exit()

print(f"Категорія «{name}»: буде видалено записів: {len(items)}")
if input("Напишіть ТАК, щоб видалити: ").strip().upper() != "ТАК":
    print("Нічого не змінено.")
    sys.exit()

auto_add.backup()
with db.get_connection() as conn:
    for item in items:
        conn.execute("DELETE FROM equipment_components "
                     "WHERE component_id = ?", (item["id"],))
        conn.execute("DELETE FROM equipment WHERE id = ?", (item["id"],))
        db._log_change(conn, "equipment", item["id"], "name",
                       db.equipment_label(item, with_range=False), None)
print("Видалено. Копія бази лежить у папці backups.")
