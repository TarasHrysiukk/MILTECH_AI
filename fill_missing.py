"""Дозаповнення порожніх полів у наявних записах, порціями.

Приклади:
  python fill_missing.py --list
  python fill_missing.py "Бронетехніка" --limit 10
  python fill_missing.py "Бронетехніка" --retry   (пройти пропущені ще раз)
"""
import argparse
import json
import re
from datetime import date

import ai_client
import auto_add
import db
import search_client

PROGRESS = db.BASE_DIR / "backups" / "fill_progress.json"

# Щоб одна країна не з'являлась під різними назвами
ALIASES = {
    "сполучені штати америки": "США", "сполучені штати": "США",
    "usa": "США", "united states": "США",
    "об'єднані арабські емірати": "ОАЕ", "великобританія": "Велика Британія",
    "united kingdom": "Велика Британія", "ukraine": "Україна",
    "germany": "Німеччина", "france": "Франція", "china": "Китай",
    "кнр": "Китай", "чеська республіка": "Чехія", "республіка корея": "Південна Корея",
}

# Вартість навмисно не заповнюється: тут AI найчастіше помиляється
FIELDS = ("type", "purpose", "caliber", "specifications", "max_range_km",
          "year_developed", "year_adopted")
COUNTRY_FIELDS = {"manufacturer_country": "manufacturer_country_id",
                  "origin_country": "origin_country_id"}


def empty(value):
    return value in (None, "")


def needs_work(item):
    return any(empty(item[f]) for f in (
        "manufacturer_id", "origin_country_id", "purpose", "operators"))


def country_id(name):
    """id країни з довідника або None. Нових країн скрипт не створює."""
    if not isinstance(name, str) or re.search(r"[,/]", name):
        return None
    name = ALIASES.get(name.strip().casefold(), name.strip())
    for row in db.get_countries():
        if row["name"].casefold() == name.casefold():
            return row["id"]
    return None


# Кирилиця -> латиниця: «БМП-1» в англійських джерелах пишеться «BMP-1»
LATIN = str.maketrans({
    **dict(zip("абвгґдезиійклмнопрстуфхц",
               ["a", "b", "v", "h", "g", "d", "e", "z", "y", "i", "y", "k",
                "l", "m", "n", "o", "p", "r", "s", "t", "u", "f", "kh", "ts"])),
    "є": "ye", "ж": "zh", "ї": "yi", "ч": "ch", "ш": "sh", "щ": "shch",
    "ю": "yu", "я": "ya", "ь": "",
})


def relevant(sources, label):
    """Лишає тільки сторінки, де згадано саме цей зразок."""
    words = re.findall(r"[\w\-.]+", label.casefold())
    # Позначення моделі: слова з латиницею або цифрами
    keys = [w.strip("-.") for w in words if re.search(r"[a-z\d]", w)]
    keys = keys or [max(words, key=len)]

    def squash(text):
        return re.sub(r"[\s\-]", "", text.casefold())

    def found(key, text):
        return (squash(key) in text
                or squash(key.translate(LATIN)) in text)

    return [s for s in sources
            if all(found(k, squash(s["title"] + " " + s["text"]))
                   for k in keys)]


def fill(item):
    """Заповнює порожні поля одного запису. Повертає назви заповнених."""
    label = db.equipment_label(item, with_range=False)
    sources = relevant(auto_add._sources(
        f"{label} manufacturer country of origin operators specifications"),
        label)
    if not sources:
        return []
    categories = [c["name"] for c in db.get_categories()]
    card = auto_add._ask(
        auto_add.PROMPT.read_text(encoding="utf-8"),
        f"ЗАПИТ: {label}\nКАТЕГОРІЇ: {categories}\n"
        "Назви країн пиши українською, по одній.\n\n"
        f"{auto_add._block(sources)}")
    facts = auto_add._verify(card, sources)

    data = {f: card[f] for f in FIELDS if f in facts and empty(item[f])}
    if item["category_name"] in ("Бронетехніка", "Військова техніка"):
        data.pop("max_range_km", None)
    for key, column in COUNTRY_FIELDS.items():
        if key in facts and empty(item[column]):
            found = country_id(card[key])
            if found:
                data[column] = found
    if "manufacturer" in facts and empty(item["manufacturer_id"]):
        maker = str(card["manufacturer"]).strip()
        data["manufacturer_id"] = auto_add._id_by_name(
            db.get_manufacturers, maker,
            lambda n: db.add_manufacturer(
                n, country_id(card.get("manufacturer_country"))))
    for f in ("year_developed", "year_adopted"):
        if f in data:
            data[f] = int(data[f])
    if "specifications" in data:
        data["specifications"] = str(data["specifications"])
    developed = data.get("year_developed") or item["year_developed"]
    adopted = data.get("year_adopted") or item["year_adopted"]
    if developed and adopted and adopted < developed:
        data.pop("year_developed", None)
        data.pop("year_adopted", None)

    operators = []
    if "operators" in facts and empty(item["operators"]):
        operators = {country_id(c) for c in card["operators"]} - {None}
    if not data and not operators:
        return []

    source_ids = {}
    links = []
    for field, numbers in facts.items():
        column = COUNTRY_FIELDS.get(field, field)
        key = "manufacturer_id" if column == "manufacturer" else column
        if key in data or (column == "operators" and operators):
            for n in numbers:
                if n not in source_ids:
                    source_ids[n] = auto_add._source_id(sources[n - 1])
                links.append((source_ids[n], column))

    today = date.today().isoformat()
    changes = dict(data, info_date=today)
    if item["verification_status"] in ("unconfirmed", "missing"):
        changes["verification_status"] = "single_source"
    with db.get_connection() as conn:
        for column, value in changes.items():
            conn.execute(f"UPDATE equipment SET {column} = ?, "
                         "updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                         (value, item["id"]))
            db._log_change(conn, "equipment", item["id"], column,
                           item.get(column), value)
        for operator in operators:
            conn.execute("INSERT OR IGNORE INTO equipment_operators "
                         "VALUES (?, ?)", (item["id"], operator))
    for source_id, column in links:
        db.add_equipment_source(item["id"], source_id, column, today)
    return list(data) + (["operators"] if operators else [])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("category", nargs="?")
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--retry", action="store_true")
    args = parser.parse_args()

    items = [i for i in db.get_equipment() if needs_work(i)]
    if args.list or not args.category:
        counts = {}
        for i in items:
            counts[i["category_name"]] = counts.get(i["category_name"], 0) + 1
        for name, number in sorted(counts.items(), key=lambda x: -x[1]):
            print(f"{number:5}  {name}")
        return

    PROGRESS.parent.mkdir(exist_ok=True)
    done = set(json.loads(PROGRESS.read_text())) if PROGRESS.exists() else set()
    queue = [i for i in items
             if i["category_name"] == args.category
             and (args.retry or i["id"] not in done)][:args.limit]
    if not queue:
        print("Немає що заповнювати. Перевірте назву категорії (--list) "
              "або додайте --retry.")
        return

        auto_add.backup()
    # Запам'ятовуємо, де закінчувалась історія до запуску
    with db.get_connection() as conn:
        start = conn.execute(
            "SELECT COALESCE(MAX(id), 0) FROM change_history").fetchone()[0]

    for number, item in enumerate(queue, 1):
        label = db.equipment_label(item, with_range=False)
        try:
            filled = fill(item)
        except (ai_client.AIError, search_client.SearchError) as error:
            print(f"Зупинено: {error}")
            break
        except Exception as error:
            print(f"{number}. {label}: помилка ({error})")
            continue
        print(f"{number}. {label}: "
              f"{', '.join(filled) if filled else 'нічого не підтверджено'}")
        done.add(item["id"])
        PROGRESS.write_text(json.dumps(sorted(done)))

    # Усе, що додалось за цей запуск, позначаємо як зміни AI
    with db.get_connection() as conn:
        conn.execute("UPDATE change_history SET changed_by = 'ai' "
                     "WHERE id > ?", (start,))


if __name__ == "__main__":
    main()
