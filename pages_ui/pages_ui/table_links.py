"""Клік по рядку таблиці відкриває базу техніки з відібраними записами."""
import streamlit as st

from pages_ui import equipment_page


def clicked_row(rows, key, ignore=(), **options):
    """Показує таблицю. Повертає номер рядка, по якому клацнули, або None."""
    counter = f"{key}_n"
    event = st.dataframe(
        rows, key=f"{key}_{st.session_state.get(counter, 0)}",
        on_select="rerun", selection_mode="single-cell", **options)
    cells = event.selection.cells
    if not cells or cells[0][1] in ignore:
        return None
    # Новий ключ знімає виділення, щоб клік спрацював і наступного разу
    st.session_state[counter] = st.session_state.get(counter, 0) + 1
    return cells[0][0]


def open_equipment(title, ids):
    """Переходить у базу техніки, де видно тільки записи з ids."""
    for key in ("equipment_query", "equipment_category", "equipment_status"):
        st.session_state.pop(key, None)
    st.session_state["equipment_only"] = {"title": title, "ids": list(ids)}
    st.session_state["equipment_tabs"] = equipment_page.TABS[0]
    st.switch_page(st.Page(equipment_page.show,
                           title="База військової техніки",
                           url_path="equipment"))


def open_editor(equipment_id):
    """Відкриває редагування одного запису в базі техніки."""
    st.session_state.pop("equipment_only", None)
    st.session_state["edit_equipment_pick"] = equipment_id
    st.session_state["equipment_tabs"] = equipment_page.TABS[3]
    st.switch_page(st.Page(equipment_page.show,
                           title="База військової техніки",
                           url_path="equipment"))
