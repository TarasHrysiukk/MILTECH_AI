import streamlit as st

import db
import excel_export

# Підпис фільтра -> поле запису
FILTERS = {
    "Категорія": "category_name",
    "Підкатегорія": "subcategory_name",
    "Країна виробника": "manufacturer_country",
    "Країна походження": "origin_country",
    "Виробник": "manufacturer_name",
}


def show():
    st.title("Excel-звіти")
    items = db.get_equipment()
    if not items:
        st.info("У базі ще немає техніки.")
        return

    st.caption("Порожній фільтр означає «усі».")
    for label, key in FILTERS.items():
        # Варіанти беремо лише з тих записів, що пройшли попередні фільтри
        options = sorted({i[key] for i in items if i[key]})
        chosen = st.multiselect(label, options, key=f"report_{key}")
        if chosen:
            items = [i for i in items if i[key] in chosen]

    query = st.text_input("Пошук за назвою, типом або призначенням").casefold()
    if query:
        items = [
            i for i in items
            if query in " ".join(
                [db.equipment_label(i), i["type"] or "", i["purpose"] or ""]
            ).casefold()
        ]

    st.write(f"**Записів у звіті: {len(items)}**")
    if not items:
        return
    st.dataframe(
        [{"Назва": db.equipment_label(i), "Категорія": i["category_name"],
          "Країна виробника": i["manufacturer_country"]} for i in items],
        hide_index=True,
    )

    if st.button("Сформувати Excel", type="primary"):
        content = excel_export.build_report(items)
        path = excel_export.save_report(content)
        st.success(f"Звіт збережено: {path}")
        st.download_button(
            "Завантажити", content, file_name=path.name,
            mime="application/vnd.openxmlformats-officedocument."
                 "spreadsheetml.sheet",
        )
