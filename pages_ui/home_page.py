"""Головна сторінка: стан бази одним поглядом."""
from datetime import datetime

import streamlit as st

import backup_tools
import db

# Поля, за якими вважаємо картку неповною
KEY_FIELDS = ("category_name", "manufacturer_name", "manufacturer_country",
              "type", "specifications")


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
        st.dataframe(
            sorted(totals.values(), key=lambda r: r["Записів"], reverse=True),
            hide_index=True,
        )
    else:
        st.info("База порожня. Почніть з «Автододавання».")

    files = backup_tools.list_backups()
    if files:
        newest = datetime.fromtimestamp(files[0].stat().st_mtime)
        st.caption(f"Остання резервна копія: {newest:%d.%m.%Y %H:%M}")
    else:
        st.warning("Резервних копій ще немає: створіть у «Налаштуваннях».")
