import streamlit as st

import db
from pages_ui.table_links import clicked_row, open_equipment


def _flash(ok, message):
    """Запам'ятати повідомлення, щоб показати його після оновлення сторінки."""
    st.session_state["sources_flash"] = (ok, message)


def _show_flash():
    flash = st.session_state.pop("sources_flash", None)
    if flash:
        ok, message = flash
        if ok:
            st.success(message)
        else:
            st.error(message)


def _tab_view(sources):
    query = st.text_input("Пошук за назвою, видавцем, посиланням або нотатками")
    if query:
        q = query.casefold()
        sources = [
            s for s in sources
            if q in " ".join(
                [s["title"], s["url"] or "", s["publisher"] or "", s["notes"] or ""]
            ).casefold()
        ]

    st.caption(f"Знайдено джерел: {len(sources)}")
    if not sources:
        st.info("Джерел поки немає. Додайте перше на вкладці «Додати».")
        return

    table = [
        {
            "Назва": s["title"],
            "Видавець": s["publisher"],
            "Посилання": s["url"],
            "Нотатки": s["notes"],
            "Використань": s["usage_count"],
        }
        for s in sources
    ]
    st.caption("Клацніть по назві джерела, щоб побачити техніку, де воно "
               "використане.")
    row = clicked_row(
        table,
        key="sources_table",
        ignore=("Посилання",),
        width="stretch",
        hide_index=True,
        column_config={
            "Посилання": st.column_config.LinkColumn("Посилання"),
        },
    )
    if row is not None:
        picked = sources[row]
        open_equipment(f"Джерело: {picked['title']}",
                       _used_in(picked["id"]))


def _used_in(source_id):
    """Техніка, де джерело підтверджує факт або вартість."""
    with db.get_connection() as conn:
        rows = conn.execute(
            "SELECT equipment_id AS id FROM equipment_sources "
            "WHERE source_id = ? UNION "
            "SELECT id FROM equipment WHERE cost_source_id = ?",
            (source_id, source_id)).fetchall()
    return [r["id"] for r in rows]


def _tab_add():
    # Номер форми змінюється після успішного додавання,
    # тому поля очищаються лише тоді, коли запис справді збережено
    n = st.session_state.get("source_form_n", 0)

    with st.form(f"add_source_form_{n}"):
        title = st.text_input("Назва джерела *")
        url = st.text_input("Посилання (https://...)")
        publisher = st.text_input("Видавець / організація")
        notes = st.text_area("Нотатки")
        submitted = st.form_submit_button("Додати джерело")

    if submitted:
        ok, message = db.add_source(title, url, publisher, notes)
        if ok:
            st.session_state["source_form_n"] = n + 1
            _flash(ok, message)
            st.rerun()
        else:
            st.error(message)


def _tab_edit(sources):
    if not sources:
        st.info("Немає джерел для редагування.")
        return

    by_id = {s["id"]: s for s in sources}
    source_id = st.selectbox(
        "Оберіть джерело",
        options=list(by_id.keys()),
        format_func=lambda i: by_id[i]["title"],
    )
    s = by_id[source_id]

    with st.form(f"edit_source_form_{source_id}"):
        title = st.text_input("Назва джерела *", value=s["title"])
        url = st.text_input("Посилання", value=s["url"] or "")
        publisher = st.text_input("Видавець / організація",
                                  value=s["publisher"] or "")
        notes = st.text_area("Нотатки", value=s["notes"] or "")
        save = st.form_submit_button("Зберегти зміни")

    if save:
        ok, message = db.update_source(source_id, title, url, publisher, notes)
        _flash(ok, message)
        st.rerun()

    st.divider()
    st.subheader("Видалення")
    if s["usage_count"]:
        st.warning(
            f"Це джерело використовується в записах техніки ({s['usage_count']}), "
            "тому видалити його не можна."
        )
    confirm = st.checkbox(
        f"Так, видалити «{s['title']}»", key=f"confirm_delete_source_{source_id}"
    )
    if st.button("Видалити джерело", disabled=not confirm,
                 key=f"delete_source_{source_id}"):
        ok, message = db.delete_source(source_id)
        _flash(ok, message)
        st.rerun()


def show():
    st.title("Джерела інформації")
    _show_flash()

    sources = db.get_sources()
    tab_view, tab_add, tab_edit = st.tabs(
        ["Перегляд", "Додати", "Редагувати / видалити"]
    )
    with tab_view:
        _tab_view(sources)
    with tab_add:
        _tab_add()
    with tab_edit:
        _tab_edit(sources)