"""Одноразове наповнення бази 7 зразковими записами.

Запуск з кореня проєкту:
    .\.venv\Scripts\python.exe seed_samples.py
Скрипт можна запускати повторно: існуюче він пропускає.
"""
import db

DATE = "2026-12-25"

COUNTRIES = [
    "Німеччина", "Греція", "Хорватія", "Угорщина", "Італія", "Литва",
    "Нідерланди", "Катар", "Україна", "Франція", "Велика Британія",
    "Саудівська Аравія", "ОАЕ", "Туреччина", "Канада", "Індія", "Швеція",
    "США", "Норвегія", "Малайзія", "Мексика",
]

# (назва, країна, сайт)
MANUFACTURERS = [
    ("KNDS Deutschland", "Німеччина", "https://knds.com"),
    ("MBDA", "Франція", "https://www.mbda-systems.com"),
    ("Baykar", "Туреччина", "https://baykartech.com"),
    ("Lockheed Martin", "США", ""),
    ("Dockstavarvet", "Швеція", "https://www.dockstavarvet.se"),
    ("Raytheon Missiles & Defense", "США", ""),
]

# ключ: (назва, посилання, видавець)
SOURCES = {
    "wiki_exc": ("Wikipedia: M982 Excalibur",
                 "https://en.wikipedia.org/wiki/M982_Excalibur", "Wikipedia"),
    "dote": ("DOT&E: Excalibur, FY2014",
             "https://www.dote.osd.mil/Portals/97/pub/reports/FY2014/army/2014excalibur_xm92.pdf",
             "Міноборони США (DOT&E)"),
    "knds_pzh": ("KNDS: PzH 2000",
                 "https://knds.de/en/systems-products/tracked-vehicles/artillery/pzh-2000",
                 "KNDS"),
    "gm_pzh": ("Global Military: PzH 2000",
               "https://www.globalmilitary.net/vehicles/pzh-2000",
               "Global Military"),
    "knds_a6m": ("KNDS: Leopard 2 A6M",
                 "https://knds.com/en/products/leopard/leopard-2A6M", "KNDS"),
    "knds_a6": ("KNDS: Leopard 2 A6",
                "https://knds.com/en/products/systems/leopard/leopard-2-a6",
                "KNDS"),
    "mwi": ("Modern War Institute: Leopard 2A6 (екіпаж, озброєння)",
            "https://mwi.westpoint.edu/?p=19516", "Modern War Institute"),
    "wiki_storm": ("Wikipedia: Storm Shadow",
                   "https://en.wikipedia.org/wiki/Storm_Shadow", "Wikipedia"),
    "csis": ("CSIS Missile Threat: SCALP EG / Storm Shadow",
             "https://missilethreat.csis.org/missile/apache-ap/", "CSIS"),
    "dmn": ("Defense Media Network: Storm Shadow at war",
            "https://defensemedianetwork.com/stories/storm-shadow-at-war",
            "Defense Media Network"),
    "aft": ("Airforce Technology: Storm Shadow / SCALP",
            "https://www.airforce-technology.com/projects/storm-shadow-missile/",
            "Airforce Technology"),
    "defpost": ("The Defense Post: SCALP missile guide",
                "https://thedefensepost.com/2026/01/12/scalp-missile-guide/",
                "The Defense Post"),
    "mezha": ("Mezha: Storm Shadow",
              "https://mezha.media/en/?p=96389", "Mezha"),
    "baykar": ("Baykar: Bayraktar TB2",
               "https://baykartech.com/en/uav/bayraktar-tb2", "Baykar"),
    "janes_pl": ("Janes: Poland buys Turkish UAVs",
                 "https://janes.com/defence-news/news-detail/poland-buys-turkish-uavs",
                 "Janes"),
    "janes_tk": ("Janes: Turkmenistan confirmed as Bayraktar TB2 customer",
                 "https://janes.com/osint-insights/defence-news/air/turkmenistan-confirmed-as-bayraktar-tb2-uas-customer",
                 "Janes"),
    "janes_id": ("Janes: Indo Defence 2022, Baykar",
                 "https://janes.com/defence-news/indo-defence-2022-baykar-in-talks-with-indonesian-government-on-bayraktar-tb2-akinci-uavs",
                 "Janes"),
    "wiki_tb2": ("Wikipedia: Bayraktar TB2",
                 "https://en.wikipedia.org/wiki/Bayraktar_TB2", "Wikipedia"),
    "armyrec_tb2": ("Army Recognition: Bayraktar TB2",
                    "https://armyrecognition.com/military-products/army/unmanned-systems/unmanned-aerial-vehicles/bayraktar-tb2",
                    "Army Recognition"),
    "baykar_az": ("Bayraktar Tech (AZ): Bayraktar TB2",
                  "https://bayraktartech.az/en/page/bayraktar-tb2/", "Baykar (AZ)"),
    "usaf_f16": ("USAF: F-16 Fighting Falcon (fact sheet)",
                 "https://www.wads.ang.af.mil/About-Us/Fact-Sheets/Article/633011/f-16-fighting-falcon/",
                 "US Air Force"),
    "airspace": ("Air & Space Forces Magazine: F-16 Fighting Falcon",
                 "https://www.airandspaceforces.com/weapons/f-16",
                 "Air & Space Forces Magazine"),
    "migflug": ("MiGFlug: General Dynamics F-16 Fighting Falcon",
                "https://migflug.com/afterburner/aircraft/f-16-fighting-falcon/",
                "MiGFlug"),
    "afm_f16": ("Air Force Magazine 2015: F-16 Fighting Falcon",
                "https://www.airandspaceforces.com/PDF/MagazineArchive/Magazine%20Documents/2015/October%202015/1015classics.pdf",
                "Air Force Magazine"),
    "saab_cb90": ("Saab: Combat boat CB90 Next Generation",
                  "https://www.saab.com/products/docksta-cb90", "Saab"),
    "wiki_cb90": ("Wikipedia: CB90-class fast assault craft",
                  "https://en.wikipedia.org/wiki/CB90-class_fast_assault_craft",
                  "Wikipedia"),
    "navtech": ("Naval Technology: Combat Boat 90 HSM",
                "https://www.naval-technology.com/projects/combat-boat-90-hsm/",
                "Naval Technology"),
    "saab_pdf": ("Saab: Docksta CB 90HSM (брошура)",
                 "https://www.saab.com/globalassets/products/kockums/saab_dockstacb90hsm.pdf",
                 "Saab"),
    "armyrec_cb90": ("Army Recognition: Saab CB90 Next Generation",
                     "https://armyrecognition.com/news/navy-news/2024/saab-to-produce-ten-combat-boats-for-sweden-based-on-the-cb90-next-generation-design",
                     "Army Recognition"),
}

# Порядок важливий: Excalibur має бути раніше за PzH 2000, який його використовує
EQUIPMENT = [
    {
        "name": "M982 Excalibur", "modification": "",
        "category": "Боєприпаси",
        "type": "Керований артилерійський снаряд",
        "purpose": "Керований артилерійський снаряд збільшеної дальності для точного ураження цілей",
        "caliber": "155 мм", "max_range_km": 40.0,
        "manufacturer": "Raytheon Missiles & Defense",
        "man_country": "США", "origin_country": "США",
        "year_developed": 1992, "year_adopted": 2007,
        "specifications": (
            "Маса 48 кг; довжина 100 см; боєзаряд PBXN-9 5,4 кг; наведення GPS + інерціальне; "
            "точність 4 м (CEP), в інших джерелах до 10 м. "
            "Наведення: Raytheon (США); корпус, база й боєзаряд: BAE Systems Bofors (Швеція). "
            "Дальність за джерелами 35-57 км залежно від версії (Ia-1: 23 км; Ia-2/Ib: 40 км). "
            "Сумісні гармати: M777, M198, M109A6/A7, AS-90, PzH 2000, G6, Archer, Caesar."
        ),
        "operators": ["Канада", "Німеччина", "Індія", "Італія", "Нідерланди",
                      "Швеція", "США", "Велика Британія", "Україна"],
        "uses": [],
        "cost": 68000.0, "currency": "USD", "cost_source": "wiki_exc",
        "status": "disputed",
        "sources": [
            ("wiki_exc", None), ("wiki_exc", "max_range_km"),
            ("wiki_exc", "operators"), ("wiki_exc", "cost"),
            ("wiki_exc", "year_developed"), ("wiki_exc", "year_adopted"),
            ("dote", "max_range_km"), ("dote", "specifications"),
        ],
    },
    {
        "name": "PzH 2000", "modification": "",
        "category": "Артилерія", "type": "Самохідна гаубиця", "purpose": "",
        "caliber": "155 мм L/52 (гармата), 7,62 мм MG3 (кулемет)",
        "max_range_km": 54.0,
        "manufacturer": "KNDS Deutschland",
        "man_country": "Німеччина", "origin_country": "Німеччина",
        "year_developed": None, "year_adopted": None,
        "specifications": (
            "Екіпаж 5. Бойова маса 57 т. Двигун 736 кВт (1000 к.с.). "
            "Швидкість понад 60 км/год по дорозі. Запас ходу понад 420 км. "
            "Габарити 11,7 x 3,5 x 3,4 м. Боєкомплект 60 споряджених снарядів. "
            "Дальність стрільби за KNDS до 54 км (знак перед числом на сторінці "
            "неоднозначний, перевірити). Розроблена в 1980-1990-х роках KNDS і Rheinmetall."
        ),
        "operators": ["Німеччина", "Греція", "Хорватія", "Угорщина", "Італія",
                      "Литва", "Нідерланди", "Катар", "Україна"],
        "uses": [("M982 Excalibur", "")],
        "cost": None, "currency": "", "cost_source": None,
        "status": "single_source",
        "sources": [
            ("knds_pzh", None), ("knds_pzh", "specifications"),
            ("knds_pzh", "max_range_km"),
            ("gm_pzh", "operators"), ("gm_pzh", "specifications"),
        ],
    },
    {
        "name": "Leopard 2", "modification": "A6M",
        "category": "Бронетехніка", "type": "Основний бойовий танк",
        "purpose": "",
        "caliber": "120 мм L55/L55A1 (гладкоствольна гармата), 7,62 мм (кулемет)",
        "max_range_km": None,
        "manufacturer": "KNDS Deutschland",
        "man_country": "Німеччина", "origin_country": "Німеччина",
        "year_developed": None, "year_adopted": None,
        "specifications": (
            "Екіпаж 4. Довжина до 10,97 м, ширина 3,77-4,00 м, висота 2,64 м. "
            "Маса 65 т. Двигун 1500 к.с. (1100 кВт). Швидкість до 70 км/год. "
            "Запас ходу 450 км. Дані KNDS для варіанту A6M."
        ),
        "operators": [], "uses": [],
        "cost": None, "currency": "", "cost_source": None,
        "status": "single_source",
        "sources": [
            ("knds_a6m", None), ("knds_a6m", "specifications"),
            ("knds_a6", "caliber"), ("knds_a6", "specifications"),
            ("mwi", "specifications"),
        ],
    },
    {
        "name": "Storm Shadow / SCALP-EG", "modification": "",
        "category": "Ракетне озброєння",
        "type": "Крилата ракета повітряного базування",
        "purpose": "Ураження заздалегідь визначених нерухомих цілей",
        "caliber": "", "max_range_km": 550.0,
        "manufacturer": "MBDA",
        "man_country": "Франція", "origin_country": "Франція",
        "year_developed": 1994, "year_adopted": 2003,
        "specifications": (
            "Довжина 5,1 м; діаметр 0,48 м; розмах крил 3 м; маса 1300 кг. "
            "Боєголовка BROACH (двоступенева, проникна) 450 кг (інші джерела: 400 кг, 300 кг). "
            "Двигун Microturbo TRI 60-30 (5,4 кН). Швидкість Mach 0,95. "
            "Дальність: 550 км (Wikipedia); 250-400 км (CSIS); експортні версії близько 250 км (Mezha). "
            "Спільна розробка Франції та Великої Британії; французька назва SCALP-EG."
        ),
        "operators": ["Франція", "Велика Британія", "Італія", "Греція",
                      "Саудівська Аравія", "ОАЕ", "Україна"],
        "uses": [],
        "cost": None, "currency": "", "cost_source": None,
        "status": "disputed",
        "sources": [
            ("wiki_storm", None), ("wiki_storm", "max_range_km"),
            ("wiki_storm", "year_developed"), ("wiki_storm", "year_adopted"),
            ("wiki_storm", "specifications"),
            ("csis", "max_range_km"), ("csis", "operators"),
            ("csis", "specifications"),
            ("dmn", "specifications"), ("aft", "manufacturer"),
            ("defpost", "operators"), ("mezha", "max_range_km"),
        ],
    },
    {
        "name": "Bayraktar TB2", "modification": "",
        "category": "БПЛА",
        "type": "Ударний БПЛА середньої висоти великої тривалості (MALE)",
        "purpose": "Розвідка, спостереження та ударні місії",
        "caliber": "MAM-C, MAM-L, SMM (керовані мініатюрні боєприпаси)",
        "max_range_km": None,
        "manufacturer": "Baykar",
        "man_country": "Туреччина", "origin_country": "Туреччина",
        "year_developed": 2014, "year_adopted": None,
        "specifications": (
            "За даними виробника (Baykar): злітна маса 700 кг; корисне навантаження 150 кг; "
            "двигун 100 к.с.; тривалість польоту 18+ годин; стеля 20 000 футів; "
            "швидкість 90-110 вузлів; модифікації TB2-A/B/C/D. "
            "Розмах крила 12 м, довжина 6,5 м (Janes). Перший політ: серпень 2014. "
            "Розбіжності: злітна маса 650 кг (Janes, 2022) або 630 кг із навантаженням 55 кг (Janes); "
            "тривалість польоту 24 год (Janes) або 27 год (Baykar Azerbaijan); "
            "дальність радіозв'язку менше 300 км (Baykar Azerbaijan) або 150 км (Janes)."
        ),
        "operators": ["Туреччина", "Україна"], "uses": [],
        "cost": None, "currency": "", "cost_source": None,
        "status": "disputed",
        "sources": [
            ("baykar", None), ("baykar", "specifications"),
            ("janes_pl", "specifications"), ("janes_tk", "specifications"),
            ("janes_id", "specifications"), ("baykar_az", "specifications"),
            ("wiki_tb2", "year_developed"), ("wiki_tb2", "operators"),
            ("armyrec_tb2", "caliber"),
        ],
    },
    {
        "name": "F-16 Fighting Falcon", "modification": "C/D",
        "category": "Авіація", "type": "Багатоцільовий винищувач",
        "purpose": "Повітряний бій і ураження наземних цілей",
        "caliber": "AGM-65 Maverick, AGM-88 HARM, JASSM, JDAM",
        "max_range_km": None,
        "manufacturer": "Lockheed Martin",
        "man_country": "США", "origin_country": "США",
        "year_developed": 1974, "year_adopted": 1981,
        "specifications": (
            "Екіпаж: 1 (C) або 2 (D). Розмах крила 9,8 м; довжина 14,8 м; висота 4,8 м. "
            "Злітна маса до 16 875 кг. Швидкість Mach 2 на висоті. "
            "Стеля понад 15 км (50 000 футів). Перегінна дальність понад 1740 морських миль. "
            "Перший політ прототипу YF-16: 1974; перший політ F-16C: 19 червня 1984. "
            "Початкова готовність для Block 25-32: 1981. "
            "Раніше виробник General Dynamics."
        ),
        "operators": [], "uses": [],
        "cost": None, "currency": "", "cost_source": None,
        "status": "single_source",
        "sources": [
            ("usaf_f16", None), ("usaf_f16", "specifications"),
            ("airspace", "year_adopted"), ("airspace", "manufacturer"),
            ("migflug", "year_developed"), ("afm_f16", "caliber"),
        ],
    },
    {
        "name": "Combat Boat 90 (CB90)", "modification": "HSM / Next Generation",
        "category": "ВМС", "type": "Швидкісний десантний катер",
        "purpose": "Швидке перевезення морської піхоти та інших підрозділів",
        "caliber": "", "max_range_km": None,
        "manufacturer": "Dockstavarvet",
        "man_country": "Швеція", "origin_country": "Швеція",
        "year_developed": None, "year_adopted": 1991,
        "specifications": (
            "Алюмінієвий корпус. Водотоннажність: порожнього 18 т, повна 24,5 т. "
            "Довжина 16,3 м (корпус 14,9 м), ширина 3,8 м, осадка 0,9 м. "
            "Максимальна швидкість понад 40 вузлів; крейсерська 38 вузлів (стан моря 1 і менше). "
            "Дальність 300 морських миль. Двигуни 2 x 900 к.с., водомети. "
            "Екіпаж 3 особи, десант до 18 військових (інші джерела: до 21). "
            "Дані для варіанту CB90HSM (Next Generation)."
        ),
        "operators": ["Швеція", "Норвегія", "Малайзія", "Мексика", "Греція", "США"],
        "uses": [],
        "cost": 22220000.0, "currency": "SEK", "cost_source": "wiki_cb90",
        "status": "single_source",
        "sources": [
            ("saab_cb90", None), ("saab_cb90", "specifications"),
            ("wiki_cb90", "year_adopted"), ("wiki_cb90", "cost"),
            ("navtech", "specifications"), ("saab_pdf", "operators"),
            ("armyrec_cb90", "specifications"),
        ],
    },
]


def norm(text):
    return (text or "").strip().casefold()


def find_country(name):
    for c in db.get_countries():
        if norm(c["name"]) == norm(name):
            return c["id"]
    return None


def ensure_country(name):
    country_id = find_country(name)
    if country_id is None:
        db.add_country(name)
        country_id = find_country(name)
        print(f"  + країна: {name}")
    return country_id


def find_manufacturer(name):
    for m in db.get_manufacturers():
        if norm(m["name"]) == norm(name):
            return m["id"]
    return None


def ensure_manufacturer(name, country, website):
    manufacturer_id = find_manufacturer(name)
    if manufacturer_id is None:
        db.add_manufacturer(name, ensure_country(country), website, "", "")
        manufacturer_id = find_manufacturer(name)
        print(f"  + виробник: {name}")
    return manufacturer_id


def find_source(url):
    wanted = url.rstrip("/").casefold()
    for s in db.get_sources():
        if (s["url"] or "").rstrip("/").casefold() == wanted:
            return s["id"]
    return None


def ensure_source(title, url, publisher):
    source_id = find_source(url)
    if source_id is None:
        db.add_source(title, url, publisher, "")
        source_id = find_source(url)
        print(f"  + джерело: {title}")
    return source_id


def find_category(name):
    for c in db.get_categories():
        if c["parent_id"] is None and norm(c["name"]) == norm(name):
            return c["id"]
    return None


def find_equipment(name, modification):
    for e in db.get_equipment():
        if norm(e["name"]) == norm(name) and \
                norm(e["modification"]) == norm(modification):
            return e["id"]
    return None


def main():
    db.init_db()

    print("Країни:")
    for name in COUNTRIES:
        ensure_country(name)

    print("Виробники:")
    for name, country, website in MANUFACTURERS:
        ensure_manufacturer(name, country, website)

    print("Джерела:")
    source_ids = {}
    for key, (title, url, publisher) in SOURCES.items():
        source_ids[key] = ensure_source(title, url, publisher)

    can_link = hasattr(db, "add_equipment_source")
    if not can_link:
        print("УВАГА: у db.py немає add_equipment_source (частина C), "
              "прив'язки джерел до фактів пропущено.")

    print("Техніка:")
    for rec in EQUIPMENT:
        label = f"{rec['name']} {rec['modification']}".strip()
        category_id = find_category(rec["category"])
        if category_id is None:
            print(f"  ! категорію «{rec['category']}» не знайдено, "
                  f"запис «{label}» буде без категорії")

        component_ids = []
        for comp_name, comp_mod in rec["uses"]:
            comp_id = find_equipment(comp_name, comp_mod)
            if comp_id is None:
                print(f"  ! складову «{comp_name}» не знайдено")
            else:
                component_ids.append(comp_id)

        data = {
            "name": rec["name"],
            "modification": rec["modification"],
            "category_id": category_id,
            "subcategory_id": None,
            "type": rec["type"],
            "purpose": rec["purpose"],
            "manufacturer_id": find_manufacturer(rec["manufacturer"]),
            "manufacturer_country_id": find_country(rec["man_country"]),
            "origin_country_id": find_country(rec["origin_country"]),
            "year_developed": rec["year_developed"],
            "year_adopted": rec["year_adopted"],
            "caliber": rec["caliber"],
            "max_range_km": rec["max_range_km"],
            "specifications": rec["specifications"],
            "cost": rec["cost"],
            "currency": rec["currency"],
            "cost_source_id": source_ids.get(rec["cost_source"]),
            "info_date": DATE,
            "verification_status": rec["status"],
        }
        operator_ids = [find_country(c) for c in rec["operators"]]

        ok, message = db.add_equipment(data, operator_ids, component_ids)
        print(f"  {'+' if ok else '='} {label}: {message}")

        equipment_id = find_equipment(rec["name"], rec["modification"])
        if can_link and equipment_id:
            added = 0
            for source_key, field in rec["sources"]:
                ok, _ = db.add_equipment_source(
                    equipment_id, source_ids[source_key], field, DATE)
                added += 1 if ok else 0
            print(f"      прив'язок джерел додано: {added}")

    print("Готово.")


if __name__ == "__main__":
    main()