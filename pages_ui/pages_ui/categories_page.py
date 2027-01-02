import streamlit as st

from db import (add_category, delete_category, get_categories, get_equipment,
                rename_category)
from pages_ui.table_links import clicked_row, open_equipment


def show():
    st.title("Категорії")

    categories = get_categories()
    top_level = [c for c in categories if c["parent_id"] is None]

    # --- Перегляд ---
    st.subheader("Усі категорії")
    st.caption("Клацніть по рядку, щоб побачити техніку цієї категорії.")
    row = clicked_row(
        [
            {
                "Категорія": c["parent_name"] or c["name"],
                "Підкатегорія": c["name"] if c["parent_name"] else "—",
                "Записів техніки": c["equipment_count"],
                "Підкатегорій": c["children_count"],
            }
            for c in categories
        ],
        key="categories_table",
        width="stretch",
        hide_index=True,
    )
    if row is not None:
        picked = categories[row]
        open_equipment(
            f"Категорія: {picked['name']}",
            [i["id"] for i in get_equipment()
             if picked["id"] in (i["category_id"], i["subcategory_id"])])

    # --- Додавання ---
    st.subheader("Додати категорію або підкатегорію")
    new_name = st.text_input("Назва", key="new_cat_name")
    parent_options = {"— (категорія верхнього рівня)": None}
    parent_options.update({c["name"]: c["id"] for c in top_level})
    parent_label = st.selectbox(
        "Батьківська категорія", list(parent_options), key="new_cat_parent"
    )
    if st.button("Додати"):
        ok, msg = add_category(new_name, parent_options[parent_label])
        (st.success if ok else st.error)(msg)
        if ok:
            st.rerun()

    if not categories:
        return

    labels = {
        (f"{c['parent_name']} → {c['name']}" if c["parent_name"] else c["name"]):
            c["id"]
        for c in categories
    }

    # --- Перейменування ---
    st.subheader("Перейменувати")
    rename_label = st.selectbox("Категорія", list(labels), key="rename_pick")
    renamed = st.text_input("Нова назва", key="rename_new")
    if st.button("Перейменувати"):
        ok, msg = rename_category(labels[rename_label], renamed)
        (st.success if ok else st.error)(msg)
        if ok:
            st.rerun()

    # --- Видалення ---
    st.subheader("Видалити")
    delete_label = st.selectbox("Категорія", list(labels), key="delete_pick")
    confirm = st.checkbox("Так, я хочу видалити цю категорію", key="delete_ok")
    if st.button("Видалити", disabled=not confirm):
        ok, msg = delete_category(labels[delete_label])
        (st.success if ok else st.error)(msg)
        if ok:
            st.rerun()