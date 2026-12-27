import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "database" / "miltech.db"

INITIAL_CATEGORIES = [
    "Авіація",
    "ППО / ПРО",
    "Бронетехніка",
    "Артилерія",
    "Ракетне озброєння",
    "БПЛА",
    "ВМС",
    "Боєприпаси",
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS countries (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    name    TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS categories (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    name      TEXT NOT NULL,
    parent_id INTEGER REFERENCES categories(id),
    UNIQUE (name, parent_id)
);

CREATE TABLE IF NOT EXISTS manufacturers (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    name           TEXT NOT NULL UNIQUE,
    country_id     INTEGER REFERENCES countries(id),
    website        TEXT,
    specialization TEXT,
    products       TEXT,
    created_at     TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at     TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS sources (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    title      TEXT NOT NULL,
    url        TEXT,
    publisher  TEXT,
    notes      TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS equipment (
    id                     INTEGER PRIMARY KEY AUTOINCREMENT,
    name                   TEXT NOT NULL,
    modification           TEXT,
    category_id            INTEGER REFERENCES categories(id),
    subcategory_id         INTEGER REFERENCES categories(id),
    type                   TEXT,
    purpose                TEXT,
    manufacturer_id        INTEGER REFERENCES manufacturers(id),
    manufacturer_country_id INTEGER REFERENCES countries(id),
    origin_country_id      INTEGER REFERENCES countries(id),
    year_developed         INTEGER,
    year_adopted           INTEGER,
    caliber                TEXT,
    specifications         TEXT,
    cost                   REAL,
    currency               TEXT,
    cost_source_id         INTEGER REFERENCES sources(id),
    info_date              TEXT,
    verification_status    TEXT NOT NULL DEFAULT 'unconfirmed'
        CHECK (verification_status IN
            ('confirmed', 'single_source', 'unconfirmed', 'disputed', 'missing')),
    created_at             TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at             TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS equipment_operators (
    equipment_id INTEGER NOT NULL REFERENCES equipment(id) ON DELETE CASCADE,
    country_id   INTEGER NOT NULL REFERENCES countries(id),
    PRIMARY KEY (equipment_id, country_id)
);

CREATE TABLE IF NOT EXISTS equipment_sources (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    equipment_id INTEGER NOT NULL REFERENCES equipment(id) ON DELETE CASCADE,
    source_id    INTEGER NOT NULL REFERENCES sources(id),
    field_name   TEXT,
    info_date    TEXT
);

CREATE TABLE IF NOT EXISTS change_history (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    table_name TEXT NOT NULL,
    record_id  INTEGER NOT NULL,
    field_name TEXT,
    old_value  TEXT,
    new_value  TEXT,
    changed_by TEXT NOT NULL DEFAULT 'user',
    changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def _migrate(conn):
    """Додає нові поля й таблиці до вже існуючої бази."""
    columns = [r["name"] for r in conn.execute("PRAGMA table_info(equipment)")]
    if "max_range_km" not in columns:
        conn.execute("ALTER TABLE equipment ADD COLUMN max_range_km REAL")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS equipment_components (
            parent_id    INTEGER NOT NULL
                REFERENCES equipment(id) ON DELETE CASCADE,
            component_id INTEGER NOT NULL REFERENCES equipment(id),
            PRIMARY KEY (parent_id, component_id),
            CHECK (parent_id != component_id)
        )
        """
    )


def init_db():
    with get_connection() as conn:
        conn.executescript(SCHEMA)
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:
            conn.executemany(
                "INSERT INTO categories (name) VALUES (?)",
                [(name,) for name in INITIAL_CATEGORIES],
            )
            conn.execute("PRAGMA user_version = 1")
        _migrate(conn)

def list_tables():
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()
    return [row["name"] for row in rows]

def get_categories():
    """Усі категорії з кількістю записів техніки та підкатегорій."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT c.id, c.name, c.parent_id,
                   p.name AS parent_name,
                   (SELECT COUNT(*) FROM equipment e
                    WHERE e.category_id = c.id OR e.subcategory_id = c.id)
                       AS equipment_count,
                    (SELECT COUNT(*) FROM categories s
                    WHERE s.parent_id = c.id) AS children_count
            FROM categories c
            LEFT JOIN categories p ON p.id = c.parent_id
            ORDER BY COALESCE(p.name, c.name), c.parent_id IS NOT NULL, c.name
            """
        ).fetchall()
    return [dict(r) for r in rows]


def _log_change(conn, table, record_id, field, old, new):
    conn.execute(
        "INSERT INTO change_history "
        "(table_name, record_id, field_name, old_value, new_value) "
        "VALUES (?, ?, ?, ?, ?)",
        (table, record_id, field, old, new),
    )

def _category_exists(conn, name, parent_id, exclude_id=None):
    """Дублікат категорії в межах одного батька, без урахування регістру."""
    rows = conn.execute(
        "SELECT id, name FROM categories WHERE parent_id IS ?", (parent_id,)
    ).fetchall()
    return any(
        r["name"].casefold() == name.casefold() and r["id"] != exclude_id
        for r in rows
    )

def add_category(name, parent_id=None):
    name = name.strip()
    if not name:
        return False, "Назва не може бути порожньою."
    with get_connection() as conn:
        if _category_exists(conn, name, parent_id):
            return False, "Така категорія вже існує."
        cur = conn.execute(
            "INSERT INTO categories (name, parent_id) VALUES (?, ?)",
            (name, parent_id),
        )
        _log_change(conn, "categories", cur.lastrowid, "name", None, name)
    return True, "Категорію додано."


def rename_category(category_id, new_name):
    new_name = new_name.strip()
    if not new_name:
        return False, "Назва не може бути порожньою."
    with get_connection() as conn:
        row = conn.execute(
            "SELECT name, parent_id FROM categories WHERE id = ?",
            (category_id,),
        ).fetchone()
        if row is None:
            return False, "Категорію не знайдено."
        if _category_exists(conn, new_name, row["parent_id"],
                            exclude_id=category_id):
            return False, "Така категорія вже існує."
        conn.execute(
            "UPDATE categories SET name = ? WHERE id = ?",
            (new_name, category_id),
        )
        _log_change(conn, "categories", category_id, "name",
                    row["name"], new_name)
    return True, "Категорію перейменовано."


def delete_category(category_id):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT name FROM categories WHERE id = ?", (category_id,)
        ).fetchone()
        if row is None:
            return False, "Категорію не знайдено."
        children = conn.execute(
            "SELECT COUNT(*) FROM categories WHERE parent_id = ?",
            (category_id,),
        ).fetchone()[0]
        if children:
            return False, f"Спочатку видаліть підкатегорії ({children})."
        used = conn.execute(
            "SELECT COUNT(*) FROM equipment "
            "WHERE category_id = ? OR subcategory_id = ?",
            (category_id, category_id),
        ).fetchone()[0]
        if used:
            return False, f"Категорія використовується в записах техніки ({used})."
        conn.execute("DELETE FROM categories WHERE id = ?", (category_id,))
        _log_change(conn, "categories", category_id, "name", row["name"], None)
    return True, "Категорію видалено."
    # ---------- Допоміжна функція ----------

def _name_exists(conn, table, name, exclude_id=None):
    """Перевірка дубліката без урахування регістру (працює і для кирилиці)."""
    rows = conn.execute(f"SELECT id, name FROM {table}").fetchall()
    return any(
        r["name"].casefold() == name.casefold() and r["id"] != exclude_id
        for r in rows
    )


# ---------- Країни ----------

def get_countries():
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT c.id, c.name,
                   (SELECT COUNT(*) FROM manufacturers m
                    WHERE m.country_id = c.id) AS manufacturers_count
            FROM countries c
            ORDER BY c.name
            """
        ).fetchall()
    return [dict(r) for r in rows]


def add_country(name):
    name = name.strip()
    if not name:
        return False, "Назва не може бути порожньою."
    with get_connection() as conn:
        if _name_exists(conn, "countries", name):
            return False, "Така країна вже існує."
        cur = conn.execute("INSERT INTO countries (name) VALUES (?)", (name,))
        _log_change(conn, "countries", cur.lastrowid, "name", None, name)
    return True, "Країну додано."


def rename_country(country_id, new_name):
    new_name = new_name.strip()
    if not new_name:
        return False, "Назва не може бути порожньою."
    with get_connection() as conn:
        row = conn.execute(
            "SELECT name FROM countries WHERE id = ?", (country_id,)
        ).fetchone()
        if row is None:
            return False, "Країну не знайдено."
        if _name_exists(conn, "countries", new_name, exclude_id=country_id):
            return False, "Така країна вже існує."
        conn.execute(
            "UPDATE countries SET name = ? WHERE id = ?", (new_name, country_id)
        )
        _log_change(conn, "countries", country_id, "name", row["name"], new_name)
    return True, "Країну перейменовано."


def delete_country(country_id):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT name FROM countries WHERE id = ?", (country_id,)
        ).fetchone()
        if row is None:
            return False, "Країну не знайдено."
        used = conn.execute(
            """
            SELECT
              (SELECT COUNT(*) FROM manufacturers WHERE country_id = ?)
            + (SELECT COUNT(*) FROM equipment
               WHERE manufacturer_country_id = ? OR origin_country_id = ?)
            + (SELECT COUNT(*) FROM equipment_operators WHERE country_id = ?)
            """,
            (country_id, country_id, country_id, country_id),
        ).fetchone()[0]
        if used:
            return False, f"Країна використовується в інших записах ({used})."
        conn.execute("DELETE FROM countries WHERE id = ?", (country_id,))
        _log_change(conn, "countries", country_id, "name", row["name"], None)
    return True, "Країну видалено."


# ---------- Виробники ----------

def get_manufacturers():
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT m.id, m.name, m.country_id, c.name AS country_name,
                   m.website, m.specialization, m.products,
                   (SELECT COUNT(*) FROM equipment e
                    WHERE e.manufacturer_id = m.id) AS equipment_count
            FROM manufacturers m
            LEFT JOIN countries c ON c.id = m.country_id
            ORDER BY m.name
            """
        ).fetchall()
    return [dict(r) for r in rows]


def add_manufacturer(name, country_id=None, website="", specialization="",
                     products=""):
    name = name.strip()
    if not name:
        return False, "Назва не може бути порожньою."
    with get_connection() as conn:
        if _name_exists(conn, "manufacturers", name):
            return False, "Такий виробник вже існує."
        cur = conn.execute(
            "INSERT INTO manufacturers "
            "(name, country_id, website, specialization, products) "
            "VALUES (?, ?, ?, ?, ?)",
            (name, country_id, website.strip(), specialization.strip(),
             products.strip()),
        )
        _log_change(conn, "manufacturers", cur.lastrowid, "name", None, name)
    return True, "Виробника додано."


def update_manufacturer(manufacturer_id, name, country_id, website,
                        specialization, products):
    name = name.strip()
    if not name:
        return False, "Назва не може бути порожньою."
    new_values = {
        "name": name,
        "country_id": country_id,
        "website": website.strip(),
        "specialization": specialization.strip(),
        "products": products.strip(),
    }
    with get_connection() as conn:
        old = conn.execute(
            "SELECT * FROM manufacturers WHERE id = ?", (manufacturer_id,)
        ).fetchone()
        if old is None:
            return False, "Виробника не знайдено."
        if _name_exists(conn, "manufacturers", name,
                        exclude_id=manufacturer_id):
            return False, "Такий виробник вже існує."
        changed = [f for f, v in new_values.items() if (old[f] or None) != (v or None)]
        if not changed:
            return False, "Нічого не змінено."
        conn.execute(
            "UPDATE manufacturers SET name = ?, country_id = ?, website = ?, "
            "specialization = ?, products = ?, updated_at = CURRENT_TIMESTAMP "
            "WHERE id = ?",
            (name, country_id, new_values["website"],
             new_values["specialization"], new_values["products"],
             manufacturer_id),
        )
        for field in changed:
            _log_change(conn, "manufacturers", manufacturer_id, field,
                        None if old[field] is None else str(old[field]),
                        None if new_values[field] is None
                        else str(new_values[field]))
    return True, "Виробника оновлено."


def delete_manufacturer(manufacturer_id):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT name FROM manufacturers WHERE id = ?", (manufacturer_id,)
        ).fetchone()
        if row is None:
            return False, "Виробника не знайдено."
        used = conn.execute(
            "SELECT COUNT(*) FROM equipment WHERE manufacturer_id = ?",
            (manufacturer_id,),
        ).fetchone()[0]
        if used:
            return False, f"Виробник використовується в записах техніки ({used})."
        conn.execute("DELETE FROM manufacturers WHERE id = ?", (manufacturer_id,))
        _log_change(conn, "manufacturers", manufacturer_id, "name",
                    row["name"], None)
    return True, "Виробника видалено."

    # ---------- Джерела інформації ----------

def _validate_source(title, url):
    """Повертає текст помилки або None, якщо все гаразд."""
    if not title:
        return "Назва джерела не може бути порожньою."
    if url and not url.lower().startswith(("http://", "https://")):
        return "Посилання має починатися з http:// або https://"
    return None


def _source_duplicate(conn, title, url, exclude_id=None):
    """Дублікат: однакове посилання, а якщо посилання немає, то однакова назва."""
    rows = conn.execute("SELECT id, title, url FROM sources").fetchall()
    for r in rows:
        if r["id"] == exclude_id:
            continue
        if url:
            if (r["url"] or "").rstrip("/").casefold() == url.rstrip("/").casefold():
                return True
        elif not r["url"] and r["title"].casefold() == title.casefold():
            return True
    return False


def get_sources():
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT s.id, s.title, s.url, s.publisher, s.notes, s.created_at,
                   (SELECT COUNT(*) FROM equipment e
                    WHERE e.cost_source_id = s.id)
                 + (SELECT COUNT(*) FROM equipment_sources es
                    WHERE es.source_id = s.id) AS usage_count
            FROM sources s
            """
        ).fetchall()
    result = [dict(r) for r in rows]
    result.sort(key=lambda r: r["title"].casefold())
    return result


def add_source(title, url="", publisher="", notes=""):
    title, url = title.strip(), url.strip()
    error = _validate_source(title, url)
    if error:
        return False, error
    with get_connection() as conn:
        if _source_duplicate(conn, title, url):
            return False, "Таке джерело вже існує."
        cur = conn.execute(
            "INSERT INTO sources (title, url, publisher, notes) "
            "VALUES (?, ?, ?, ?)",
            (title, url, publisher.strip(), notes.strip()),
        )
        _log_change(conn, "sources", cur.lastrowid, "title", None, title)
    return True, "Джерело додано."


def update_source(source_id, title, url, publisher, notes):
    title, url = title.strip(), url.strip()
    error = _validate_source(title, url)
    if error:
        return False, error
    new_values = {
        "title": title,
        "url": url,
        "publisher": publisher.strip(),
        "notes": notes.strip(),
    }
    with get_connection() as conn:
        old = conn.execute(
            "SELECT * FROM sources WHERE id = ?", (source_id,)
        ).fetchone()
        if old is None:
            return False, "Джерело не знайдено."
        if _source_duplicate(conn, title, url, exclude_id=source_id):
            return False, "Таке джерело вже існує."
        changed = [f for f, v in new_values.items()
                   if (old[f] or None) != (v or None)]
        if not changed:
            return False, "Нічого не змінено."
        conn.execute(
            "UPDATE sources SET title = ?, url = ?, publisher = ?, notes = ? "
            "WHERE id = ?",
            (title, url, new_values["publisher"], new_values["notes"],
             source_id),
        )
        for field in changed:
            _log_change(conn, "sources", source_id, field,
                        None if old[field] is None else str(old[field]),
                        new_values[field] or None)
    return True, "Джерело оновлено."


def delete_source(source_id):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT title FROM sources WHERE id = ?", (source_id,)
        ).fetchone()
        if row is None:
            return False, "Джерело не знайдено."
        used = conn.execute(
            """
            SELECT
              (SELECT COUNT(*) FROM equipment WHERE cost_source_id = ?)
            + (SELECT COUNT(*) FROM equipment_sources WHERE source_id = ?)
            """,
            (source_id, source_id),
        ).fetchone()[0]
        if used:
            return False, f"Джерело використовується в записах техніки ({used})."
        conn.execute("DELETE FROM sources WHERE id = ?", (source_id,))
        _log_change(conn, "sources", source_id, "title", row["title"], None)
    return True, "Джерело видалено."

    # ---------- Історія змін ----------

def get_change_history(table_name=None, limit=500):
    """Останні записи історії змін (новіші зверху)."""
    query = (
        "SELECT id, table_name, record_id, field_name, old_value, new_value, "
        "changed_by, changed_at FROM change_history"
    )
    params = []
    if table_name:
        query += " WHERE table_name = ?"
        params.append(table_name)
    query += " ORDER BY id DESC LIMIT ?"
    params.append(limit)
    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(r) for r in rows]


def get_history_tables():
    """Назви таблиць, для яких уже є записи в історії."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT DISTINCT table_name FROM change_history ORDER BY table_name"
        ).fetchall()
    return [r["table_name"] for r in rows]

# ---------- Військова техніка ----------

VERIFICATION_STATUSES = {
    "confirmed": "Підтверджено",
    "single_source": "Одне джерело",
    "unconfirmed": "Не підтверджено",
    "disputed": "Суперечливо",
    "missing": "Інформація відсутня",
}


def equipment_label(item, with_range=True):
    """Назва для показу: «IRIS-T SLM (до 40 км)»."""
    label = item["name"]
    if item.get("modification"):
        label += f" {item['modification']}"
    if with_range and item.get("max_range_km") is not None:
        label += f" (до {item['max_range_km']:g} км)"
    return label


def get_equipment():
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT e.id, e.name, e.modification,
                   e.category_id, e.subcategory_id,
                   c.name  AS category_name,
                   sc.name AS subcategory_name,
                    e.type, e.purpose,
                   e.manufacturer_id, e.manufacturer_country_id,
                   e.origin_country_id, e.cost_source_id,
                   m.name  AS manufacturer_name,
                   mc.name AS manufacturer_country,
                   oc.name AS origin_country,
                   e.year_developed, e.year_adopted, e.caliber,
                   e.max_range_km,
                   e.specifications, e.cost, e.currency,
                   s.title AS cost_source,
                   e.info_date, e.verification_status,
                   (SELECT group_concat(co.name, ', ')
                    FROM equipment_operators eo
                    JOIN countries co ON co.id = eo.country_id
                    WHERE eo.equipment_id = e.id) AS operators,
                   (SELECT group_concat(
                        ce.name || CASE WHEN COALESCE(ce.modification, '') <> ''
                                        THEN ' ' || ce.modification ELSE '' END,
                        ', ')
                    FROM equipment_components ec
                    JOIN equipment ce ON ce.id = ec.component_id
                    WHERE ec.parent_id = e.id) AS components,
                   (SELECT group_concat(
                        pe.name || CASE WHEN COALESCE(pe.modification, '') <> ''
                                        THEN ' ' || pe.modification ELSE '' END,
                        ', ')
                    FROM equipment_components ec
                    JOIN equipment pe ON pe.id = ec.parent_id
                    WHERE ec.component_id = e.id) AS used_in
            FROM equipment e
            LEFT JOIN categories c  ON c.id  = e.category_id
            LEFT JOIN categories sc ON sc.id = e.subcategory_id
            LEFT JOIN manufacturers m ON m.id = e.manufacturer_id
            LEFT JOIN countries mc ON mc.id = e.manufacturer_country_id
            LEFT JOIN countries oc ON oc.id = e.origin_country_id
            LEFT JOIN sources s ON s.id = e.cost_source_id
            """
        ).fetchall()
    result = [dict(r) for r in rows]
    result.sort(key=lambda r: (r["name"].casefold(),
                               (r["modification"] or "").casefold()))
    return result


def add_equipment(data, operator_ids=(), component_ids=()):
    """data: словник із полями таблиці equipment (без id та дат створення)."""
    from datetime import datetime

    name = (data.get("name") or "").strip()
    modification = (data.get("modification") or "").strip()
    if not name:
        return False, "Назва не може бути порожньою."

    year_dev = data.get("year_developed")
    year_adopted = data.get("year_adopted")
    if year_dev and year_adopted and year_adopted < year_dev:
        return False, "Рік прийняття на озброєння не може бути раніше року розробки."

    cost = data.get("cost")
    currency = (data.get("currency") or "").strip()
    if cost is not None and not currency:
        return False, "Для вартості потрібно вказати валюту."

    info_date = (data.get("info_date") or "").strip()
    if info_date:
        try:
            datetime.strptime(info_date, "%Y-%m-%d")
        except ValueError:
            return False, "Дата має бути у форматі РРРР-ММ-ДД, наприклад 2026-12-19."

    status = data.get("verification_status") or "unconfirmed"
    if status not in VERIFICATION_STATUSES:
        return False, "Невідомий статус перевірки."

    with get_connection() as conn:
        rows = conn.execute(
            "SELECT name, modification FROM equipment"
        ).fetchall()
        for r in rows:
            if (r["name"].casefold() == name.casefold()
                    and (r["modification"] or "").casefold()
                    == modification.casefold()):
                return False, "Така техніка (назва + модифікація) вже є в базі."

        cur = conn.execute(
            """
            INSERT INTO equipment
              (name, modification, category_id, subcategory_id, type, purpose,
               manufacturer_id, manufacturer_country_id, origin_country_id,
               year_developed, year_adopted, caliber, max_range_km,
               specifications, cost, currency, cost_source_id, info_date,
               verification_status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                name, modification,
                data.get("category_id"), data.get("subcategory_id"),
                (data.get("type") or "").strip(),
                (data.get("purpose") or "").strip(),
                data.get("manufacturer_id"),
                data.get("manufacturer_country_id"),
                data.get("origin_country_id"),
                year_dev, year_adopted,
                (data.get("caliber") or "").strip(),
                data.get("max_range_km"),
                (data.get("specifications") or "").strip(),
                cost, currency,
                data.get("cost_source_id"),
                info_date, status,
            ),
        )
        equipment_id = cur.lastrowid
        for country_id in set(operator_ids):
            conn.execute(
                "INSERT INTO equipment_operators (equipment_id, country_id) "
                "VALUES (?, ?)",
                (equipment_id, country_id),
            )
        for component_id in set(component_ids):
            conn.execute(
                "INSERT INTO equipment_components (parent_id, component_id) "
                "VALUES (?, ?)",
                (equipment_id, component_id),
            )
        label = f"{name} {modification}".strip()
        _log_change(conn, "equipment", equipment_id, "name", None, label)
    return True, "Техніку додано."

_EQUIPMENT_FIELDS = [
    "name", "modification", "category_id", "subcategory_id", "type",
    "purpose", "manufacturer_id", "manufacturer_country_id",
    "origin_country_id", "year_developed", "year_adopted", "caliber",
    "max_range_km", "specifications", "cost", "currency", "cost_source_id",
    "info_date", "verification_status",
]

# Поля-посилання: у історії показуємо назви, а не номери
_EQUIPMENT_FK_FIELDS = {
    "category_id": ("categories", "name"),
    "subcategory_id": ("categories", "name"),
    "manufacturer_id": ("manufacturers", "name"),
    "manufacturer_country_id": ("countries", "name"),
    "origin_country_id": ("countries", "name"),
    "cost_source_id": ("sources", "title"),
}


def _clean_equipment(data):
    """Перевіряє й очищає дані техніки. Повертає (помилка, очищений словник)."""
    from datetime import datetime

    name = (data.get("name") or "").strip()
    if not name:
        return "Назва не може бути порожньою.", None

    year_dev = data.get("year_developed") or None
    year_adopted = data.get("year_adopted") or None
    if year_dev and year_adopted and year_adopted < year_dev:
        return "Рік прийняття на озброєння не може бути раніше року розробки.", None

    cost = data.get("cost") or None
    currency = (data.get("currency") or "").strip()
    if cost is not None and not currency:
        return "Для вартості потрібно вказати валюту.", None

    info_date = (data.get("info_date") or "").strip()
    if info_date:
        try:
            datetime.strptime(info_date, "%Y-%m-%d")
        except ValueError:
            return "Дата має бути у форматі РРРР-ММ-ДД, наприклад 2026-12-19.", None

    status = data.get("verification_status") or "unconfirmed"
    if status not in VERIFICATION_STATUSES:
        return "Невідомий статус перевірки.", None

    return None, {
        "name": name,
        "modification": (data.get("modification") or "").strip(),
        "category_id": data.get("category_id"),
        "subcategory_id": data.get("subcategory_id"),
        "type": (data.get("type") or "").strip(),
        "purpose": (data.get("purpose") or "").strip(),
        "manufacturer_id": data.get("manufacturer_id"),
        "manufacturer_country_id": data.get("manufacturer_country_id"),
        "origin_country_id": data.get("origin_country_id"),
        "year_developed": year_dev,
        "year_adopted": year_adopted,
        "caliber": (data.get("caliber") or "").strip(),
        "max_range_km": data.get("max_range_km") or None,
        "specifications": (data.get("specifications") or "").strip(),
        "cost": cost,
        "currency": currency,
        "cost_source_id": data.get("cost_source_id"),
        "info_date": info_date,
        "verification_status": status,
    }


def _display_value(conn, field, value):
    """Значення для історії: для посилань підставляє назву."""
    if value is None or value == "":
        return None
    if field in _EQUIPMENT_FK_FIELDS:
        table, column = _EQUIPMENT_FK_FIELDS[field]
        row = conn.execute(
            f"SELECT {column} FROM {table} WHERE id = ?", (value,)
        ).fetchone()
        return row[0] if row else str(value)
    return str(value)


def _names_of(conn, sql, ids):
    names = []
    for i in ids:
        row = conn.execute(sql, (i,)).fetchone()
        if row:
            names.append(row[0])
    return ", ".join(sorted(names, key=str.casefold)) or None


_COUNTRY_NAME_SQL = "SELECT name FROM countries WHERE id = ?"
_EQUIPMENT_NAME_SQL = (
    "SELECT name || CASE WHEN COALESCE(modification, '') <> '' "
    "THEN ' ' || modification ELSE '' END FROM equipment WHERE id = ?"
)


def get_equipment_links(equipment_id):
    """Повертає (множина id країн-операторів, множина id складових)."""
    with get_connection() as conn:
        operators = {
            r["country_id"] for r in conn.execute(
                "SELECT country_id FROM equipment_operators "
                "WHERE equipment_id = ?", (equipment_id,))
        }
        components = {
            r["component_id"] for r in conn.execute(
                "SELECT component_id FROM equipment_components "
                "WHERE parent_id = ?", (equipment_id,))
        }
    return operators, components


def update_equipment(equipment_id, data, operator_ids=(), component_ids=()):
    error, new = _clean_equipment(data)
    if error:
        return False, error
    operator_ids = set(operator_ids)
    component_ids = set(component_ids)
    if equipment_id in component_ids:
        return False, "Техніка не може використовувати сама себе."

    with get_connection() as conn:
        old = conn.execute(
            "SELECT * FROM equipment WHERE id = ?", (equipment_id,)
        ).fetchone()
        if old is None:
            return False, "Запис не знайдено."

        for r in conn.execute(
                "SELECT id, name, modification FROM equipment").fetchall():
            if (r["id"] != equipment_id
                    and r["name"].casefold() == new["name"].casefold()
                    and (r["modification"] or "").casefold()
                    == new["modification"].casefold()):
                return False, "Така техніка (назва + модифікація) вже є в базі."

        old_operators, old_components = get_equipment_links(equipment_id)

        changes = []
        for field in _EQUIPMENT_FIELDS:
            if (old[field] or None) != (new[field] or None):
                changes.append((
                    field,
                    _display_value(conn, field, old[field]),
                    _display_value(conn, field, new[field]),
                ))
        if old_operators != operator_ids:
            changes.append((
                "operators",
                _names_of(conn, _COUNTRY_NAME_SQL, old_operators),
                _names_of(conn, _COUNTRY_NAME_SQL, operator_ids),
            ))
        if old_components != component_ids:
            changes.append((
                "components",
                _names_of(conn, _EQUIPMENT_NAME_SQL, old_components),
                _names_of(conn, _EQUIPMENT_NAME_SQL, component_ids),
            ))
        if not changes:
            return False, "Нічого не змінено."

        set_clause = ", ".join(f"{f} = ?" for f in _EQUIPMENT_FIELDS)
        conn.execute(
            f"UPDATE equipment SET {set_clause}, "
            "updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            [new[f] for f in _EQUIPMENT_FIELDS] + [equipment_id],
        )
        conn.execute(
            "DELETE FROM equipment_operators WHERE equipment_id = ?",
            (equipment_id,),
        )
        for country_id in operator_ids:
            conn.execute(
                "INSERT INTO equipment_operators (equipment_id, country_id) "
                "VALUES (?, ?)", (equipment_id, country_id),
            )
        conn.execute(
            "DELETE FROM equipment_components WHERE parent_id = ?",
            (equipment_id,),
        )
        for component_id in component_ids:
            conn.execute(
                "INSERT INTO equipment_components (parent_id, component_id) "
                "VALUES (?, ?)", (equipment_id, component_id),
            )
        for field, old_text, new_text in changes:
            _log_change(conn, "equipment", equipment_id, field,
                        old_text, new_text)
    return True, "Запис оновлено."


def delete_equipment(equipment_id):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT name, modification FROM equipment WHERE id = ?",
            (equipment_id,),
        ).fetchone()
        if row is None:
            return False, "Запис не знайдено."
        parents = conn.execute(
            """
            SELECT pe.name, pe.modification
            FROM equipment_components ec
            JOIN equipment pe ON pe.id = ec.parent_id
            WHERE ec.component_id = ?
            """,
            (equipment_id,),
        ).fetchall()
        if parents:
            names = ", ".join(
                f"{p['name']} {p['modification'] or ''}".strip()
                for p in parents
            )
            return False, (
                f"Цей запис входить до складу: {names}. "
                "Спочатку приберіть його зі складу цих записів."
            )
        conn.execute("DELETE FROM equipment WHERE id = ?", (equipment_id,))
        label = f"{row['name']} {row['modification'] or ''}".strip()
        _log_change(conn, "equipment", equipment_id, "name", label, None)
    return True, "Запис видалено."

    

# ---------- Джерела окремих фактів ----------

# Ключ зберігається в базі, значення показується користувачу
FACT_FIELDS = {
    "": "Запис загалом",
    "name": "Назва",
    "modification": "Модифікація",
    "category_id": "Категорія",
    "subcategory_id": "Підкатегорія",
    "type": "Тип",
    "purpose": "Призначення",
    "manufacturer": "Виробник",
    "manufacturer_country_id": "Країна виробника",
    "origin_country_id": "Країна походження",
    "year_developed": "Рік розробки",
    "year_adopted": "Рік прийняття на озброєння",
    "caliber": "Калібр",
    "max_range_km": "Максимальна дальність",
    "specifications": "Технічні характеристики",
    "operators": "Країни-оператори",
    "components": "Складові",
    "cost": "Вартість",
    "currency": "Валюта",
}


def get_equipment_sources(equipment_id):
    """Джерела, прив'язані до фактів одного запису техніки."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT es.id, es.field_name, es.info_date,
                   s.title, s.url, s.publisher
            FROM equipment_sources es
            JOIN sources s ON s.id = es.source_id
            WHERE es.equipment_id = ?
            ORDER BY es.field_name, s.title
            """,
            (equipment_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def add_equipment_source(equipment_id, source_id, field_name="", info_date=""):
    from datetime import datetime

    field_name = (field_name or "").strip()
    info_date = (info_date or "").strip()
    if info_date:
        try:
            datetime.strptime(info_date, "%Y-%m-%d")
        except ValueError:
            return False, "Дата має бути у форматі РРРР-ММ-ДД."

    with get_connection() as conn:
        source = conn.execute(
            "SELECT title FROM sources WHERE id = ?", (source_id,)
        ).fetchone()
        item = conn.execute(
            "SELECT id FROM equipment WHERE id = ?", (equipment_id,)
        ).fetchone()
        if source is None or item is None:
            return False, "Запис або джерело не знайдено."
        duplicate = conn.execute(
            "SELECT 1 FROM equipment_sources WHERE equipment_id = ? "
            "AND source_id = ? AND COALESCE(field_name, '') = ?",
            (equipment_id, source_id, field_name),
        ).fetchone()
        if duplicate:
            return False, "Це джерело вже прив'язане до цього факту."
        conn.execute(
            "INSERT INTO equipment_sources "
            "(equipment_id, source_id, field_name, info_date) "
            "VALUES (?, ?, ?, ?)",
            (equipment_id, source_id, field_name, info_date),
        )
        label = FACT_FIELDS.get(field_name, field_name)
        _log_change(conn, "equipment", equipment_id, "sources", None,
                    f"{label}: {source['title']}")
    return True, "Джерело прив'язано."


def delete_equipment_source(link_id):
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT es.equipment_id, es.field_name, s.title
            FROM equipment_sources es
            JOIN sources s ON s.id = es.source_id
            WHERE es.id = ?
            """,
            (link_id,),
        ).fetchone()
        if row is None:
            return False, "Прив'язку не знайдено."
        conn.execute("DELETE FROM equipment_sources WHERE id = ?", (link_id,))
        field = row["field_name"] or ""
        label = FACT_FIELDS.get(field, field)
        _log_change(conn, "equipment", row["equipment_id"], "sources",
                    f"{label}: {row['title']}", None)
    return True, "Прив'язку видалено."