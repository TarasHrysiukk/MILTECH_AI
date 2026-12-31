"""Автоматичне наповнення бази: пошук → AI → перевірка → збереження."""
import json
import re
import sqlite3
from datetime import date, datetime
from urllib.parse import urlparse

import ai_client
import db
import search_client

PROMPT = db.BASE_DIR / "config" / "prompts" / "equipment_card.txt"
NUMBERS = ("max_range_km", "year_developed", "year_adopted", "cost")
TEXTS = ("manufacturer", "manufacturer_country", "origin_country",
         "caliber", "specifications", "operators")


def backup():
    folder = db.BASE_DIR / "backups"
    folder.mkdir(exist_ok=True)
    target = folder / f"miltech_{datetime.now():%Y-%m-%d_%H%M%S}.db"
    src, dst = db.get_connection(), sqlite3.connect(target)
    src.backup(dst)
    src.close()
    dst.close()
     # лишаємо 10 найновіших автоматичних копій
    for old in sorted(folder.glob("miltech_????-??-??_??????.db"))[:-10]:
        old.unlink()


def _ask(system, user):
    text = ai_client.chat(system, user, json_mode=True)
    text = re.sub(r"^```(json)?|```$", "", text.strip()).strip()
    data = json.loads(text)
    return data[0] if isinstance(data, list) else data


def _sources(query):
    found = []
    for r in search_client.search(query, max_results=5):
        try:
            text = search_client.fetch_text(r["url"], max_chars=6000)
        except Exception:
            text = ""
        found.append({**r, "text": f"{r['snippet']}\n{text}"})
    return found


def _block(sources):
    return "\n\n".join(f"[{n}] {s['title']} ({s['url']})\n{s['text']}"
                       for n, s in enumerate(sources, 1))


def find_names(request, limit):
    """Які саме зразки ховаються за запитом «зенітні керовані ракети»."""
    sources = _sources(f"{request} list")
    answer = _ask(
        "Випиши конкретні зразки техніки, що відповідають запиту і прямо "
        "названі в джерелах. Якщо запит про один конкретний зразок, поверни "
        "лише одну назву. Без макетів, копій, іграшок і повторів. "
        "Нічого не додавай від себе. Відповідай JSON: "
        '{"names": ["..."]}',
        f"ЗАПИТ: {request}\nПотрібно до {limit * 3}.\n\n{_block(sources)}",
    )
    text = " ".join(s["text"] for s in sources).casefold()
    return [n for n in answer.get("names", [])
            if isinstance(n, str) and n.casefold() in text]


def _find_equipment(label):
    label = label.strip().casefold()
    for e in db.get_equipment():
        if db.equipment_label(e, with_range=False).casefold() == label:
            return e
    return None


def _has_number(value, text):
    plain = re.sub(r"(?<=\d)[ ,\u00a0](?=\d{3})", "", text)
    return re.search(rf"(?<!\d){value:g}(?!\d)", plain) is not None


def _verify(card, sources):
    """Викидає все, що не підтверджене конкретним джерелом."""
    facts = card.get("fact_sources") or {}
    good = {}
    for field, numbers in facts.items():
        ids = [n for n in numbers or []
               if isinstance(n, int) and 1 <= n <= len(sources)]
        if ids:
            good[field] = ids
    for field in TEXTS:
        if field not in good:
            card[field] = None
    for field in NUMBERS:
        try:
            value = float(card.get(field))
        except (TypeError, ValueError):
            value = None
        # Число має буквально бути в тексті вказаного джерела
        good[field] = [n for n in good.get(field, []) if value
                       and _has_number(value, sources[n - 1]["text"])]
        card[field] = value if good[field] else None
    return {f: ids for f, ids in good.items() if ids and card.get(f)}


def _id_by_name(getter, name, add=None):
    """Знаходить запис за назвою, за потреби створює."""
    if not name:
        return None
    for attempt in (1, 2):
        for row in getter():
            if row["name"].casefold() == name.strip().casefold():
                return row["id"]
        if add is None or attempt == 2:
            return None
        add(name)


def _country(name):
    return _id_by_name(db.get_countries, name, db.add_country)


def _source_id(source):
    url = source["url"].rstrip("/").casefold()
    for attempt in (1, 2):
        for s in db.get_sources():
            if (s["url"] or "").rstrip("/").casefold() == url:
                return s["id"]
        if attempt == 1:
            db.add_source(source["title"] or source["url"], source["url"],
                          urlparse(source["url"]).netloc, "Додано AI")


def add_one(name):
    """Повертає (id запису або None, повідомлення, used_by)."""
    existing = _find_equipment(name)
    if existing:
        return existing["id"], "вже є в базі", []

    sources = _sources(f"{name} specifications range operators manufacturer")
    if not sources:
        return None, "джерел не знайдено", []
    categories = [c["name"] for c in db.get_categories()]
    card = _ask(PROMPT.read_text(encoding="utf-8"),
                f"ЗАПИТ: {name}\nКАТЕГОРІЇ: {categories}\n\n{_block(sources)}")
    facts = _verify(card, sources)
    if not card.get("name") or not facts:
        return None, "немає фактів, підтверджених джерелами", []

    used = sorted({n for ids in facts.values() for n in ids})
    domains = {urlparse(sources[n - 1]["url"]).netloc for n in used}
    status = card.get("verification_status")
    if status != "disputed":
        status = "confirmed" if len(domains) > 1 and status == "confirmed" \
            else "single_source"

    manufacturer_id = None
    if card.get("manufacturer"):
        country = _country(card.get("manufacturer_country"))
        manufacturer_id = _id_by_name(
            db.get_manufacturers, card["manufacturer"],
            lambda n: db.add_manufacturer(n, country))
    source_ids = {n: _source_id(sources[n - 1]) for n in used}
    cost = card["cost"] if card.get("currency") else None
    years = {f: int(card[f]) if card[f] else None
             for f in ("year_developed", "year_adopted")}
    if all(years.values()) and years["year_adopted"] < years["year_developed"]:
        years = dict.fromkeys(years)

    data = {
        **{k: card.get(k) for k in ("name", "modification", "type", "purpose",
                                    "caliber", "max_range_km")},
        **years,
        "specifications": str(card.get("specifications") or ""),
        "category_id": _id_by_name(db.get_categories, card.get("category")),
        "manufacturer_id": manufacturer_id,
        "manufacturer_country_id": _country(card.get("manufacturer_country")),
        "origin_country_id": _country(card.get("origin_country")),
        "cost": cost,
        "currency": card.get("currency") if cost else "",
        "cost_source_id": source_ids[facts["cost"][0]] if cost else None,
        "info_date": date.today().isoformat(),
        "verification_status": status,
    }
    operators = [_country(c) for c in card.get("operators") or []]
    ok, message = db.add_equipment(data, operators)
    label = db.equipment_label(
        {"name": data["name"].strip(),
         "modification": (data["modification"] or "").strip()},
        with_range=False)
    item = _find_equipment(label)
    if not item:
        return None, message, []
    if ok:
        for field, ids in facts.items():
            field = "manufacturer" if field == "manufacturer_id" else field
            if field in db.FACT_FIELDS:
                for n in ids:
                    db.add_equipment_source(item["id"], source_ids[n], field,
                                            data["info_date"])
    return item["id"], message, card.get("used_by") or []


def link(system_id, missile_id):
    """Додає зв'язок «комплекс використовує ракету», не чіпаючи решту."""
    with db.get_connection() as conn:
        cur = conn.execute(
            "INSERT OR IGNORE INTO equipment_components "
            "(parent_id, component_id) SELECT ?, ? WHERE ? != ?",
            (system_id, missile_id, system_id, missile_id))
        if cur.rowcount:
            row = conn.execute(db._EQUIPMENT_NAME_SQL, (missile_id,)).fetchone()
            db._log_change(conn, "equipment", system_id, "components",
                           None, row[0])


def run(request, limit=3, report=print):
    """Додає до limit нових зразків та комплекси, що їх використовують."""
    backup()
    with db.get_connection() as conn:
        start = conn.execute(
            "SELECT COALESCE(MAX(id), 0) FROM change_history").fetchone()[0]
    names = [n for n in find_names(request, limit) if not _find_equipment(n)]
    if not names:
        report("Нових зразків у знайдених джерелах немає.")
    for name in names[:limit]:
        try:
            missile_id, message, systems = add_one(name)
            report(f"{name}: {message}")
            for system in systems[:3] if missile_id else []:
                system_id, message, _ = add_one(str(system))
                report(f"   комплекс {system}: {message}")
                if system_id:
                    link(system_id, missile_id)
        except (ai_client.AIError, search_client.SearchError) as error:
            report(f"Зупинено: {error}")
            break
        except Exception as error:
            report(f"{name}: помилка ({error})")
    with db.get_connection() as conn:
        conn.execute("UPDATE change_history SET changed_by = 'ai' "
                     "WHERE id > ?", (start,))