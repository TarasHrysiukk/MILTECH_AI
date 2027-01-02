from functools import partial

import streamlit as st

import db


def _flash(ok, message):
    st.session_state["equipment_flash"] = (ok, message)


def _show_flash():
    flash = st.session_state.pop("equipment_flash", None)
    if flash:
        ok, message = flash
        (st.success if ok else st.error)(message)


def _options(items, label_key, id_key="id"):
    """Список для selectbox: перший пункт — «не вказано»."""
    options = {"— (не вказано)": None}
    options.update({i[label_key]: i[id_key] for i in items})
    return options


def _category_options():
    """Категорія або «Категорія → Підкатегорія» одним списком."""
    options = {"— (не вказано)": (None, None)}
    categories = db.get_categories()
    for top in [c for c in categories if c["parent_id"] is None]:
        options[top["name"]] = (top["id"], None)
        for sub in [c for c in categories if c["parent_id"] == top["id"]]:
            options[f"{top['name']} → {sub['name']}"] = (top["id"], sub["id"])
    return options


def _index_of(options, value):
    """Позиція в списку для значення (0, якщо не знайдено)."""
    for position, option_value in enumerate(options.values()):
        if option_value == value:
            return position
    return 0


def _format_cost(item):
    if item["cost"] is None:
        return "—"
    return f"{item['cost']:,.2f} {item['currency'] or ''}".strip()


def _equipment_fields(prefix, item=None):
    """Малює поля форми (викликати всередині st.form).

    item — запис для редагування (або None для нового).
    Повертає (data, operator_ids, component_ids).
    """
    def key(name):
        return f"{prefix}_{name}"

    it = item or {}
    exclude_id = it.get("id")

    category_options = _category_options()
    countries = db.get_countries()
    country_options = _options(countries, "name")
    manufacturer_options = _options(db.get_manufacturers(), "name")
    source_options = _options(db.get_sources(), "title")
    status_options = {label: k
                      for k, label in db.VERIFICATION_STATUSES.items()}
    component_options = {
        db.equipment_label(i, with_range=False): i["id"]
        for i in db.get_equipment() if i["id"] != exclude_id
    }

    operator_ids, component_ids = set(), set()
    if item:
        operator_ids, component_ids = db.get_equipment_links(item["id"])

    st.markdown("**Основне**")
    c1, c2 = st.columns(2)
    name = c1.text_input("Назва / сімейство * (наприклад IRIS-T)",
                         value=it.get("name") or "", key=key("name"))
    modification = c2.text_input("Модифікація (наприклад SLM)",
                                 value=it.get("modification") or "",
                                 key=key("modification"))
    category_label = st.selectbox(
        "Категорія / підкатегорія", list(category_options),
        index=_index_of(category_options,
                        (it.get("category_id"), it.get("subcategory_id"))),
        key=key("category"),
    )
    c3, c4, c5 = st.columns(3)
    type_ = c3.text_input("Тип", value=it.get("type") or "", key=key("type"))
    caliber = c4.text_input("Калібр / озброєння (можна кілька через кому)",
                            value=it.get("caliber") or "", key=key("caliber"))
    max_range = c5.number_input(
        "Макс. дальність, км (0 = невідомо)", min_value=0.0,
        value=float(it.get("max_range_km") or 0.0), step=1.0, format="%.1f",
        key=key("range"),
    )
    purpose = st.text_input("Призначення", value=it.get("purpose") or "",
                            key=key("purpose"))

    st.markdown("**Виробництво**")
    c6, c7, c8 = st.columns(3)
    manufacturer_label = c6.selectbox(
        "Виробник", list(manufacturer_options),
        index=_index_of(manufacturer_options, it.get("manufacturer_id")),
        key=key("manufacturer"),
    )
    man_country_label = c7.selectbox(
        "Країна виробника", list(country_options),
        index=_index_of(country_options, it.get("manufacturer_country_id")),
        key=key("man_country"),
    )
    origin_label = c8.selectbox(
        "Країна походження", list(country_options),
        index=_index_of(country_options, it.get("origin_country_id")),
        key=key("origin"),
    )
    c9, c10 = st.columns(2)
    year_dev = c9.number_input(
        "Рік розробки (0 = невідомо)", min_value=0, max_value=2100,
        value=int(it.get("year_developed") or 0), step=1, key=key("year_dev"),
    )
    year_adopted = c10.number_input(
        "Рік прийняття на озброєння (0 = невідомо)", min_value=0,
        max_value=2100, value=int(it.get("year_adopted") or 0), step=1,
        key=key("year_adopted"),
    )

    st.markdown("**Характеристики, склад і оператори**")
    specifications = st.text_area("Основні технічні характеристики",
                                  value=it.get("specifications") or "",
                                  key=key("specs"))
    component_labels = st.multiselect(
        "Використовує (ракети, боєприпаси, складові; вони вже мають бути в базі)",
        list(component_options),
        default=[l for l, i in component_options.items()
                 if i in component_ids],
        key=key("components"),
    )
    operator_labels = st.multiselect(
        "Країни-оператори", [c["name"] for c in countries],
        default=[c["name"] for c in countries if c["id"] in operator_ids],
        key=key("operators"),
    )

    st.markdown("**Вартість і достовірність**")
    c11, c12, c13 = st.columns(3)
    cost = c11.number_input(
        "Вартість (0 = невідомо)", min_value=0.0,
        value=float(it.get("cost") or 0.0), step=1.0, format="%.2f",
        key=key("cost"),
    )
    currency = c12.text_input("Валюта (наприклад USD, EUR)",
                              value=it.get("currency") or "",
                              key=key("currency"))
    cost_source_label = c13.selectbox(
        "Джерело вартості", list(source_options),
        index=_index_of(source_options, it.get("cost_source_id")),
        key=key("cost_source"),
    )
    c14, c15 = st.columns(2)
    info_date = c14.text_input("Дата актуальності (РРРР-ММ-ДД)",
                               value=it.get("info_date") or "",
                               key=key("info_date"))
    status_label = c15.selectbox(
        "Статус перевірки", list(status_options),
        index=list(status_options.values()).index(
            it.get("verification_status") or "unconfirmed"),
        key=key("status"),
    )

    category_id, subcategory_id = category_options[category_label]
    data = {
        "name": name,
        "modification": modification,
        "category_id": category_id,
        "subcategory_id": subcategory_id,
        "type": type_,
        "purpose": purpose,
        "manufacturer_id": manufacturer_options[manufacturer_label],
        "manufacturer_country_id": country_options[man_country_label],
        "origin_country_id": country_options[origin_label],
        "year_developed": year_dev or None,
        "year_adopted": year_adopted or None,
        "caliber": caliber,
        "max_range_km": max_range or None,
        "specifications": specifications,
        "cost": cost or None,
        "currency": currency,
        "cost_source_id": source_options[cost_source_label],
        "info_date": info_date,
        "verification_status": status_options[status_label],
    }
    selected_operators = [c["id"] for c in countries
                          if c["name"] in operator_labels]
    selected_components = [component_options[l] for l in component_labels]
    return data, selected_operators, selected_components


TABS = ["Перегляд", "Структура", "Додати", "Редагувати / видалити",
        "Джерела фактів"]


def _open_from_table(table_key, ids):
    """Клік по назві в таблиці відкриває редагування цього запису."""
    cells = st.session_state[table_key]["selection"]["cells"]
    if not cells:
        return
    row, column = cells[0]
    if column != "Назва":
        return
    st.session_state["edit_equipment_pick"] = ids[row]
    st.session_state["equipment_tabs"] = TABS[3]
    # Новий ключ таблиці знімає виділення, щоб клік спрацював і вдруге
    st.session_state["equipment_table_n"] = (
        st.session_state.get("equipment_table_n", 0) + 1)


def _tab_view():
    items = db.get_equipment()
    if not items:
        st.info("Техніки поки немає. Додайте першу на вкладці «Додати».")
        return

    # Фільтр, з яким прийшли з категорій, виробників чи джерел
    only = st.session_state.get("equipment_only")
    if only:
        st.info(only["title"])
        if st.button("✖ Показати всю техніку"):
            del st.session_state["equipment_only"]
            st.rerun()
        items = [i for i in items if i["id"] in only["ids"]]

    col1, col2, col3 = st.columns([3, 2, 2])
    with col1:
        query = st.text_input(
            "Пошук (назва, виробник, тип, характеристики, оператори)",
            key="equipment_query"
        )
    with col2:
        categories = sorted({i["category_name"] for i in items
                             if i["category_name"]})
        if any(not i["category_name"] for i in items):
            categories.append("Без категорії")
        category_pick = st.selectbox("Категорія", ["— усі —"] + categories,
                                     key="equipment_category")
    with col3:
        status_labels = ["— усі —"] + list(db.VERIFICATION_STATUSES.values())
        status_pick = st.selectbox("Статус перевірки", status_labels,
                                   key="equipment_status")

    if query:
        q = query.casefold()
        items = [
            i for i in items
            if q in " ".join(
                str(i[k] or "") for k in
                ("name", "modification", "manufacturer_name", "type",
                 "purpose", "specifications", "operators", "caliber",
                 "components", "used_in")
            ).casefold()
        ]
    if category_pick != "— усі —":
        items = [i for i in items
                 if (i["category_name"] or "Без категорії") == category_pick]
    if status_pick != "— усі —":
        items = [
            i for i in items
            if db.VERIFICATION_STATUSES[i["verification_status"]] == status_pick
        ]

    st.caption(f"Знайдено записів: {len(items)}")
    if not items:
        st.info("Нічого не знайдено.")
        return

    st.caption("Клацніть по назві, щоб відкрити редагування.")
    table_key = f"equipment_table_{st.session_state.get('equipment_table_n', 0)}"
    st.dataframe(
        [
            {
                "Назва": db.equipment_label(i),
                "Категорія": i["category_name"] or "—",
                "Підкатегорія": i["subcategory_name"] or "—",
                "Тип": i["type"] or "—",
                "Виробник": i["manufacturer_name"] or "—",
                "Країна виробника": i["manufacturer_country"] or "—",
                "Країна походження": i["origin_country"] or "—",
                "Використовує": i["components"] or "—",
                "Входить до": i["used_in"] or "—",
                "Рік розробки": i["year_developed"] or "—",
                "Рік прийняття": i["year_adopted"] or "—",
                "Калібр": i["caliber"] or "—",
                "Оператори": i["operators"] or "—",
                "Вартість": _format_cost(i),
                "Дата актуальності": i["info_date"] or "—",
                "Статус": db.VERIFICATION_STATUSES[i["verification_status"]],
            }
            for i in items
        ],
        width="stretch",
        hide_index=True,
        key=table_key,
        on_select=partial(_open_from_table, table_key, [i["id"] for i in items]),
        selection_mode="single-cell",
    )


def _tab_family():
    items = db.get_equipment()
    if not items:
        st.info("Техніки поки немає.")
        return

    names = sorted({i["name"] for i in items}, key=str.casefold)
    pick = st.selectbox("Техніка / сімейство", names)
    group = [i for i in items if i["name"] == pick]
    first = group[0]

    st.subheader(pick)
    st.write(
        f"**Країна:** {first['manufacturer_country'] or '—'}  \n"
        f"**Виробник:** {first['manufacturer_name'] or '—'}"
    )
    st.markdown("**Модифікації:**")
    for i in group:
        line = f"- {db.equipment_label(i)}"
        if i["components"]:
            line += f" — використовує: {i['components']}"
        if i["used_in"]:
            line += f" — входить до: {i['used_in']}"
        st.markdown(line)


def _tab_add():
    # Основа: існуючий запис, з якого копіюються всі поля
    items = db.get_equipment()
    base_options = {"— (порожня форма)": None}
    base_options.update(
        {db.equipment_label(i, with_range=False): i for i in items}
    )
    base_label = st.selectbox(
        "Створити на основі існуючого запису (для нової модифікації)",
        list(base_options),
        key="add_base_pick",
    )
    base = base_options[base_label]

    template = None
    if base:
        # Копіюємо все, крім того, що має бути своїм у кожної модифікації
        template = {
            **base,
            "modification": "",
            "max_range_km": None,
            "info_date": "",
            "verification_status": "unconfirmed",
        }
        st.caption(
            "Поля заповнено з обраного запису. Вкажіть нову модифікацію, "
            "дальність і перевірте решту."
        )

    # Номер форми змінюється лише після успішного додавання
    n = st.session_state.get("equipment_form_n", 0)
    base_id = base["id"] if base else 0

    with st.form(f"add_equipment_form_{n}_{base_id}"):
        data, operator_ids, component_ids = _equipment_fields(
            f"add{n}_{base_id}", template
        )
        submitted = st.form_submit_button("Додати техніку")

    if submitted:
        ok, message = db.add_equipment(data, operator_ids, component_ids)
        if ok:
            st.session_state["equipment_form_n"] = n + 1
            _flash(ok, message)
            st.rerun()
        else:
            st.error(message)

def _tab_edit():
    items = db.get_equipment()
    if not items:
        st.info("Немає записів для редагування.")
        return

    by_id = {i["id"]: i for i in items}
    equipment_id = st.selectbox(
        "Оберіть запис",
        list(by_id),
        format_func=lambda i: db.equipment_label(by_id[i], with_range=False),
        key="edit_equipment_pick",
    )
    item = by_id[equipment_id]

    with st.form(f"edit_equipment_form_{equipment_id}"):
        data, operator_ids, component_ids = _equipment_fields(
            f"edit{equipment_id}", item
        )
        saved = st.form_submit_button("Зберегти зміни")

    if saved:
        ok, message = db.update_equipment(
            equipment_id, data, operator_ids, component_ids
        )
        if ok:
            _flash(ok, message)
            st.rerun()
        else:
            st.error(message)

    st.divider()
    st.subheader("Видалення")
    if item["used_in"]:
        st.warning(
            f"Цей запис входить до складу: {item['used_in']}. "
            "Видалити його можна лише після того, як приберете його з їхнього складу."
        )
    label = db.equipment_label(item, with_range=False)
    confirm = st.checkbox(f"Так, видалити «{label}»",
                          key=f"confirm_delete_equipment_{equipment_id}")
    if st.button("Видалити запис", disabled=not confirm,
                 key=f"delete_equipment_{equipment_id}"):
        ok, message = db.delete_equipment(equipment_id)
        _flash(ok, message)
        st.rerun()


def _tab_sources():
    items = db.get_equipment()
    if not items:
        st.info("Спочатку додайте техніку.")
        return

    by_id = {i["id"]: i for i in items}
    equipment_id = st.selectbox(
        "Оберіть запис",
        list(by_id),
        format_func=lambda i: db.equipment_label(by_id[i], with_range=False),
        key="sources_equipment_pick",
    )

    # Таблиця вже прив'язаних джерел
    links = db.get_equipment_sources(equipment_id)

    def fact_name(link):
        field = link["field_name"] or ""
        return db.FACT_FIELDS.get(field, field)

    if links:
        st.dataframe(
            [
                {
                    "Факт": fact_name(link),
                    "Джерело": link["title"],
                    "Посилання": link["url"] or None,
                    "Дата актуальності": link["info_date"] or "—",
                }
                for link in links
            ],
            width="stretch",
            hide_index=True,
            column_config={
                "Посилання": st.column_config.LinkColumn("Посилання"),
            },
        )
    else:
        st.info("До цього запису ще не прив'язано жодного джерела.")

    # Форма додавання
    st.subheader("Прив'язати джерело")
    sources = {s["id"]: s for s in db.get_sources()}
    if not sources:
        st.warning("Спочатку додайте джерело в розділі «Джерела інформації».")
    else:
        with st.form("add_link_form"):
            field = st.selectbox(
                "Який факт підтверджує джерело",
                list(db.FACT_FIELDS),
                format_func=lambda f: db.FACT_FIELDS[f],
            )
            source_id = st.selectbox(
                "Джерело", list(sources),
                format_func=lambda i: sources[i]["title"],
            )
            info_date = st.text_input("Дата актуальності (РРРР-ММ-ДД)")
            submitted = st.form_submit_button("Прив'язати")
        if submitted:
            ok, message = db.add_equipment_source(
                equipment_id, source_id, field, info_date
            )
            if ok:
                _flash(ok, message)
                st.rerun()
            else:
                st.error(message)

    # Видалення
    if links:
        st.subheader("Видалити прив'язку")
        by_link = {link["id"]: link for link in links}
        link_id = st.selectbox(
            "Прив'язка",
            list(by_link),
            format_func=lambda i: f"{fact_name(by_link[i])}: {by_link[i]['title']}",
            key=f"link_pick_{equipment_id}",
        )
        if st.button("Видалити прив'язку"):
            ok, message = db.delete_equipment_source(link_id)
            _flash(ok, message)
            st.rerun()


def show():
    st.title("База військової техніки")
    _show_flash()

    tab_view, tab_family, tab_add, tab_edit, tab_sources = st.tabs(
        TABS, key="equipment_tabs", on_change="rerun"
    )
    with tab_view:
        _tab_view()
    with tab_family:
        _tab_family()
    with tab_add:
        _tab_add()
    with tab_edit:
        _tab_edit()
    with tab_sources:
        _tab_sources()