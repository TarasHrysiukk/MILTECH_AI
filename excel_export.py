"""Формування Excel-звіту з записів бази."""
import io
from datetime import datetime

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

import db

EXPORTS = db.BASE_DIR / "exports"

# (заголовок стовпця, ключ у записі)
COLUMNS = [
    ("Назва", "name"), ("Модифікація", "modification"),
    ("Категорія", "category_name"), ("Підкатегорія", "subcategory_name"),
    ("Тип", "type"), ("Призначення", "purpose"),
    ("Виробник", "manufacturer_name"),
    ("Країна виробника", "manufacturer_country"),
    ("Країна походження", "origin_country"),
    ("Рік розробки", "year_developed"),
    ("Рік прийняття", "year_adopted"), ("Калібр", "caliber"),
    ("Дальність, км", "max_range_km"),
    ("Характеристики", "specifications"),
    ("Країни-оператори", "operators"), ("Складові", "components"),
    ("Використовується в", "used_in"), ("Вартість", "cost"),
    ("Валюта", "currency"), ("Дата актуальності", "info_date"),
    ("Статус перевірки", "verification_status"),
    ("Джерела (№)", "source_numbers"),
]

FONT = "Arial"
HEADER_FILL = PatternFill("solid", fgColor="1F3864")
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def _put(cell, value):
    """Записує значення. Текст з інтернету ніколи не стає формулою."""
    if value is None or value == "":
        cell.value = "—"
    elif isinstance(value, str):
        cell.value = ILLEGAL_CHARACTERS_RE.sub("", value)[:32000]
        cell.data_type = "s"
    else:
        cell.value = value


def _sheet(ws, headers, rows):
    ws.append(headers)
    for r, row in enumerate(rows, start=2):
        for c, value in enumerate(row, start=1):
            _put(ws.cell(r, c), value)

    for row in ws.iter_rows():
        for cell in row:
            cell.font = Font(name=FONT, size=10)
            cell.border = BORDER
            cell.alignment = Alignment(vertical="top", wrap_text=True)
    for cell in ws[1]:
        cell.font = Font(name=FONT, size=10, bold=True, color="FFFFFF")
        cell.fill = HEADER_FILL

    # Ширина за найдовшим рядком тексту, але не більше 60
    for number, column in enumerate(ws.columns, start=1):
        longest = max(len(line) for cell in column
                      for line in str(cell.value).split("\n"))
        ws.column_dimensions[get_column_letter(number)].width = \
            min(max(longest + 3, 10), 60)

    ws.freeze_panes = "B2"
    ws.auto_filter.ref = ws.dimensions


def build_report(items):
    """Повертає вміст XLSX-файлу (байти) для переданих записів техніки."""
    numbers = {}       # джерело -> його номер у звіті
    source_rows = []   # по рядку на пару «джерело + зразок»
    rows = []
    for item in items:
        used = {}      # номер джерела -> (джерело, факти, дати)
        for s in db.get_equipment_sources(item["id"]):
            key = (s["url"] or s["title"]).casefold()
            number = numbers.setdefault(key, len(numbers) + 1)
            entry = used.setdefault(number, (s, [], []))
            entry[1].append(db.FACT_FIELDS.get(s["field_name"] or "",
                                               s["field_name"]))
            entry[2].append(s["info_date"] or "")

        label = db.equipment_label(item, with_range=False)
        for number, (s, facts, dates) in sorted(used.items()):
            source_rows.append([number, label, s["title"], s["url"],
                                ", ".join(dict.fromkeys(facts)), max(dates)])

        values = dict(
            item,
            source_numbers=", ".join(str(n) for n in sorted(used)),
            verification_status=db.VERIFICATION_STATUSES.get(
                item["verification_status"], item["verification_status"]),
        )
        rows.append([values.get(key) for _, key in COLUMNS])

    book = Workbook()
    main = book.active
    main.title = "Техніка"
    _sheet(main, [title for title, _ in COLUMNS], rows)

    sources = book.create_sheet("Джерела")
    source_rows.sort(key=lambda r: (r[0], r[1]))
    _sheet(sources, ["№", "Зразок", "Назва джерела", "Посилання",
                     "Що підтверджує", "Дата"], source_rows)
    for row in range(2, sources.max_row + 1):
        cell = sources.cell(row, 4)
        if str(cell.value).startswith(("http://", "https://")):
            cell.hyperlink = cell.value
            cell.font = Font(name=FONT, size=10, color="0563C1",
                             underline="single")

    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def save_report(content):
    """Зберігає копію звіту в exports/ і повертає шлях."""
    EXPORTS.mkdir(exist_ok=True)
    path = EXPORTS / f"miltech_{datetime.now():%Y-%m-%d_%H%M%S}.xlsx"
    path.write_bytes(content)
    return path
