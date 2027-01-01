"""Картки від AI, що чекають на перевірку перед додаванням у базу."""
import json
from datetime import date, datetime

import auto_add
import db


def _connect():
    conn = db.get_connection()
    conn.execute(
        "CREATE TABLE IF NOT EXISTS pending_cards "
        "(id INTEGER PRIMARY KEY, card TEXT NOT NULL, created_at TEXT)")
    return conn


def all_drafts():
    with _connect() as conn:
        rows = conn.execute(
            "SELECT id, card, created_at FROM pending_cards ORDER BY id"
        ).fetchall()
    return [{"id": r["id"], "created_at": r["created_at"],
             **json.loads(r["card"])} for r in rows]


def label(card):
    return db.equipment_label(card, with_range=False)


def find(name):
    name = name.strip().casefold()
    for draft in all_drafts():
        if name in (label(draft).casefold(), draft.get("request", "").casefold()):
            return draft
    return None


def add(card):
    with _connect() as conn:
        cur = conn.execute(
            "INSERT INTO pending_cards (card, created_at) VALUES (?, ?)",
            (json.dumps(card, ensure_ascii=False),
             datetime.now().strftime("%Y-%m-%d %H:%M")))
    return cur.lastrowid


def _strip(draft):
    return {k: v for k, v in draft.items() if k not in ("id", "created_at")}


def update(draft_id, card):
    with _connect() as conn:
        conn.execute("UPDATE pending_cards SET card = ? WHERE id = ?",
                     (json.dumps(_strip(card), ensure_ascii=False), draft_id))


def delete(draft_id):
    with _connect() as conn:
        conn.execute("DELETE FROM pending_cards WHERE id = ?", (draft_id,))


def approve(draft_id, card):
    """Додає картку в базу. Повертає (успіх, повідомлення)."""
    name = (card.get("name") or "").strip()
    if not name:
        return False, "Назва не може бути порожньою."
    years = (card.get("year_developed"), card.get("year_adopted"))
    if all(years) and years[1] < years[0]:
        return False, "Рік прийняття не може бути раніше року розробки."
    if card.get("cost") and not (card.get("currency") or "").strip():
        return False, "Для вартості потрібно вказати валюту."
    if auto_add._find_equipment(label(card)):
        return False, "Такий запис уже є в базі."

    with db.get_connection() as conn:
        start = conn.execute(
            "SELECT COALESCE(MAX(id), 0) FROM change_history").fetchone()[0]

    manufacturer_id = None
    if card.get("manufacturer"):
        country = auto_add._country(card.get("manufacturer_country"))
        manufacturer_id = auto_add._id_by_name(
            db.get_manufacturers, card["manufacturer"],
            lambda n: db.add_manufacturer(n, country))
    sources = {n: auto_add._source_id(s)
               for n, s in card.get("sources", {}).items()}
    facts = card.get("facts", {})
    cost_numbers = facts.get("cost") or []

    data = {k: card.get(k) for k in (
        "name", "modification", "type", "purpose", "caliber", "max_range_km",
        "year_developed", "year_adopted", "specifications", "cost",
        "verification_status")}
    data.update({
        "category_id": auto_add._id_by_name(db.get_categories,
                                            card.get("category")),
        "manufacturer_id": manufacturer_id,
        "manufacturer_country_id": auto_add._country(
            card.get("manufacturer_country")),
        "origin_country_id": auto_add._country(card.get("origin_country")),
        "currency": card.get("currency") if card.get("cost") else "",
        "cost_source_id": (sources[str(cost_numbers[0])]
                           if card.get("cost") and cost_numbers else None),
        "info_date": date.today().isoformat(),
    })
    operators = [auto_add._country(c) for c in card.get("operators") or []]
    ok, message = db.add_equipment(data, operators)
    if not ok:
        return False, message

    item = auto_add._find_equipment(label(
        {"name": name, "modification": (card.get("modification") or "").strip()}))
    for field, numbers in facts.items():
        field = "manufacturer" if field == "manufacturer_id" else field
        if field in db.FACT_FIELDS:
            for n in numbers:
                db.add_equipment_source(item["id"], sources[str(n)], field,
                                        data["info_date"])

    # Зв'язки «комплекс → ракета», якщо друга сторона вже є в базі
    for system in card.get("used_by") or []:
        other = auto_add._find_equipment(str(system))
        if other:
            auto_add.link(other["id"], item["id"])
    for missile in card.get("uses") or []:
        other = auto_add._find_equipment(missile)
        if other:
            auto_add.link(item["id"], other["id"])

    with db.get_connection() as conn:
        conn.execute("UPDATE change_history SET changed_by = 'ai' "
                     "WHERE id > ?", (start,))
    delete(draft_id)
    return True, f"«{label(card)}» додано в базу."
