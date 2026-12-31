"""Порівняння кількох зразків техніки та вивантаження в Excel."""
import io

import streamlit as st
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

import db
import excel_export

NO_DATA = "немає даних"


def build_comparison(items):
    """Excel: зразки стовпцями, характеристики рядками, плюс аркуш джерел."""
    book = load_workbook(io.BytesIO(excel_export.build_report(items)))
    table = [list(row) for row in book["Техніка"].iter_rows(values_only=True)]
    book.remove(book["Техніка"])
    sheet = book.create_sheet("Порівняння", 0)
    book.active = 0

    thin = Side(style="thin", color="BFBFBF")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    # zip(*table) міняє місцями рядки та стовпці
    for r, line in enumerate(zip(*table), start=1):
        for c, value in enumerate(line, start=1):
            cell = sheet.cell(r, c)
            excel_export._put(cell, NO_DATA if value == "—" else value)
            cell.border = border
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            cell.font = Font(name="Arial", size=10, bold=r == 1 or c == 1)
            if cell.value == NO_DATA:
                cell.fill = PatternFill("solid", fgColor="F2F2F2")

    sheet.column_dimensions["A"].width = 24
    for c in range(2, len(items) + 2):
        sheet.column_dimensions[sheet.cell(1, c).column_letter].width = 45
    sheet.freeze_panes = "B2"

    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def show():
    st.title("Порівняння техніки")
    items = {i["id"]: i for i in db.get_equipment()}
    chosen = st.multiselect(
        "Оберіть від 2 до 5 зразків", list(items), max_selections=5,
        format_func=lambda n: db.equipment_label(items[n]),
    )
    if len(chosen) < 2:
        st.info("Оберіть щонайменше два зразки.")
        return
    selected = [items[n] for n in chosen]

    only_diff = st.checkbox("Показати тільки відмінності")
    rows = []
    for title, key in excel_export.COLUMNS:
        if key in ("name", "modification", "source_numbers"):
            continue
        values = []
        for item in selected:
            value = item.get(key)
            if key == "verification_status":
                value = db.VERIFICATION_STATUSES.get(value, value)
            values.append(NO_DATA if value in (None, "") else str(value))
        if only_diff and len(set(values)) == 1:
            continue
        row = {"Характеристика": title}
        for number, (item, value) in enumerate(zip(selected, values), 1):
            row[f"{number}. {db.equipment_label(item, with_range=False)}"] = value
        rows.append(row)
    st.table(rows)

    if st.button("Сформувати Excel", type="primary"):
        content = build_comparison(selected)
        path = excel_export.save_report(content)
        st.success(f"Звіт збережено: {path}")
        st.download_button(
            "Завантажити", content, file_name=path.name,
            mime="application/vnd.openxmlformats-officedocument."
                 "spreadsheetml.sheet",
        )
