import streamlit as st

from db import (
    add_country,
    add_manufacturer,
    delete_country,
    delete_manufacturer,
    get_countries,
    get_equipment,
    get_manufacturers,
    rename_country,
    update_manufacturer,
)
from pages_ui.table_links import clicked_row, open_equipment


def show():
    st.title("Виробники")
    tab_manufacturers, tab_countries = st.tabs(["Виробники", "Країни"])

    with tab_manufacturers:
        show_manufacturers()
    with tab_countries:
        show_countries()


def country_options(countries):
    options = {"— (не вказано)": None}
    options.update({c["name"]: c["id"] for c in countries})
    return options


def show_manufacturers():
    manufacturers = get_manufacturers()
    countries = get_countries()
    options = country_options(countries)

    # --- Перегляд ---
    st.subheader("Усі виробники")
    st.caption("Клацніть по рядку, щоб побачити техніку виробника.")
    row = clicked_row(
        [
            {
                "Назва": m["name"],
                "Країна": m["country_name"] or "—",
                "Сайт": m["website"] or "—",
                "Спеціалізація": m["specialization"] or "—",
                "Продукція": m["products"] or "—",
                "Записів техніки": m["equipment_count"],
            }
            for m in manufacturers
        ],
        key="manufacturers_table",
        width="stretch",
        hide_index=True,
    )
    if row is not None:
        picked = manufacturers[row]
        open_equipment(
            f"Виробник: {picked['name']}",
            [i["id"] for i in get_equipment()
             if i["manufacturer_id"] == picked["id"]])

    # --- Додавання ---
    st.subheader("Додати виробника")
    name = st.text_input("Назва компанії", key="new_man_name")
    country_label = st.selectbox("Країна", list(options), key="new_man_country")
    website = st.text_input("Офіційний сайт", key="new_man_site")
    spec = st.text_input("Основна спеціалізація", key="new_man_spec")
    products = st.text_area("Продукція", key="new_man_products")
    if st.button("Додати виробника"):
        ok, msg = add_manufacturer(
            name, options[country_label], website, spec, products
        )
        (st.success if ok else st.error)(msg)
        if ok:
            st.rerun()

    if not manufacturers:
        return

    labels = {m["name"]: m for m in manufacturers}

    # --- Редагування ---
    st.subheader("Редагувати виробника")
    pick = st.selectbox("Виробник", list(labels), key="edit_man_pick")
    m = labels[pick]
    # id у ключах, щоб поля оновлювались при виборі іншого виробника
    e_name = st.text_input("Назва компанії", value=m["name"],
                           key=f"edit_name_{m['id']}")
    country_names = list(options)
    current_country = m["country_name"] or "— (не вказано)"
    e_country = st.selectbox(
        "Країна", country_names,
        index=country_names.index(current_country),
        key=f"edit_country_{m['id']}",
    )
    e_site = st.text_input("Офіційний сайт", value=m["website"] or "",
                           key=f"edit_site_{m['id']}")
    e_spec = st.text_input("Основна спеціалізація",
                           value=m["specialization"] or "",
                           key=f"edit_spec_{m['id']}")
    e_products = st.text_area("Продукція", value=m["products"] or "",
                              key=f"edit_products_{m['id']}")
    if st.button("Зберегти зміни"):
        ok, msg = update_manufacturer(
            m["id"], e_name, options[e_country], e_site, e_spec, e_products
        )
        (st.success if ok else st.error)(msg)
        if ok:
            st.rerun()

    # --- Видалення ---
    st.subheader("Видалити виробника")
    del_pick = st.selectbox("Виробник", list(labels), key="delete_man_pick")
    confirm = st.checkbox("Так, я хочу видалити цього виробника",
                          key="delete_man_ok")
    if st.button("Видалити виробника", disabled=not confirm):
        ok, msg = delete_manufacturer(labels[del_pick]["id"])
        (st.success if ok else st.error)(msg)
        if ok:
            st.rerun()


def show_countries():
    countries = get_countries()

    # --- Перегляд ---
    st.subheader("Усі країни")
    st.dataframe(
        [
            {"Назва": c["name"], "Виробників": c["manufacturers_count"]}
            for c in countries
        ],
        use_container_width=True,
        hide_index=True,
    )

    # --- Додавання ---
    st.subheader("Додати країну")
    new_name = st.text_input("Назва країни", key="new_country_name")
    if st.button("Додати країну"):
        ok, msg = add_country(new_name)
        (st.success if ok else st.error)(msg)
        if ok:
            st.rerun()

    if not countries:
        return

    labels = {c["name"]: c["id"] for c in countries}

    # --- Перейменування ---
    st.subheader("Перейменувати країну")
    rename_pick = st.selectbox("Країна", list(labels), key="rename_country_pick")
    renamed = st.text_input("Нова назва", key="rename_country_new")
    if st.button("Перейменувати країну"):
        ok, msg = rename_country(labels[rename_pick], renamed)
        (st.success if ok else st.error)(msg)
        if ok:
            st.rerun()

    # --- Видалення ---
    st.subheader("Видалити країну")
    del_pick = st.selectbox("Країна", list(labels), key="delete_country_pick")
    confirm = st.checkbox("Так, я хочу видалити цю країну",
                          key="delete_country_ok")
    if st.button("Видалити країну", disabled=not confirm):
        ok, msg = delete_country(labels[del_pick])
        (st.success if ok else st.error)(msg)
        if ok:
            st.rerun()