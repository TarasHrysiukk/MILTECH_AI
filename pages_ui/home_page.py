"""Головна сторінка: стан бази одним поглядом."""
from datetime import datetime

import streamlit as st

import backup_tools
import db
from pages_ui import equipment_page

# Поля, за якими вважаємо картку неповною
KEY_FIELDS = ("category_name", "manufacturer_name", "manufacturer_country",
              "type", "specifications")


def _open_category(name):
    """Відкриває базу техніки з фільтром за обраною категорією."""
    st.session_state["home_table_n"] = (
        st.session_state.get("home_table_n", 0) + 1)
    st.session_state.pop("equipment_only", None)
    st.session_state["equipment_category"] = name
    st.session_state["equipment_tabs"] = equipment_page.TABS[0]
    st.switch_page(st.Page(equipment_page.show,
                           title="База військової техніки",
                           url_path="equipment"))


def show():
    st.title("MILTECH AI")
    st.caption("Персональна база знань про військову техніку з відкритих джерел")

    items = db.get_equipment()
    incomplete = [i for i in items if any(not i[f] for f in KEY_FIELDS)]
    confirmed = sum(i["verification_status"] == "confirmed" for i in items)

    first, second, third = st.columns(3)
    first.metric("Записів у базі", len(items))
    second.metric("Підтверджено", confirmed)
    third.metric("Неповних карток", len(incomplete),
                 help="Немає категорії, виробника, країни, типу "
                      "або характеристик")

    st.subheader("За категоріями")
    if items:
        totals = {}
        for item in items:
            name = item["category_name"] or "Без категорії"
            row = totals.setdefault(
                name, {"Категорія": name, "Записів": 0, "Неповних": 0})
            row["Записів"] += 1
            row["Неповних"] += any(not item[f] for f in KEY_FIELDS)
        rows = sorted(totals.values(), key=lambda r: r["Записів"],
                      reverse=True)
        st.caption("Клацніть по категорії, щоб побачити її техніку.")
        n = st.session_state.get("home_table_n", 0)
        event = st.dataframe(
            rows, hide_index=True, key=f"home_categories_{n}",
            on_select="rerun", selection_mode="single-cell",
        )
        if event.selection.cells:
            _open_category(rows[event.selection.cells[0][0]]["Категорія"])
    else:
        st.info("База порожня. Почніть з «Автододавання».")

    files = backup_tools.list_backups()
    if files:
        newest = datetime.fromtimestamp(files[0].stat().st_mtime)
        st.caption(f"Остання резервна копія: {newest:%d.%m.%Y %H:%M}")
    else:
        st.warning("Резервних копій ще немає: створіть у «Налаштуваннях».")
