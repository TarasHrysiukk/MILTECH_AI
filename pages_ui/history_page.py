import html

import streamlit as st

import db

TABLE_LABELS = {
    "categories": "Категорії",
    "countries": "Країни",
    "manufacturers": "Виробники",
    "sources": "Джерела",
    "equipment": "Техніка",
}

BORDER = "1px solid rgba(128,128,128,0.35)"
CELL = f"padding:6px 10px;border-bottom:{BORDER};vertical-align:top;"


def _esc(value):
    """Екранування тексту, щоб дані з бази не ламали HTML."""
    return html.escape(str(value)).replace("\n", "<br>")


def _change_cell(old, new):
    """Нове значення зверху (зелене), старе під ним (закреслене)."""
    parts = []
    if new is not None:
        parts.append(
            f'<div style="color:#3fb950;font-weight:600;word-break:break-word;">'
            f"{_esc(new)}</div>"
        )
    if old is not None:
        parts.append(
            f'<div style="opacity:0.6;text-decoration:line-through;'
            f'word-break:break-word;">{_esc(old)}</div>'
        )
    if old is None and new is not None:
        parts.append('<div style="opacity:0.6;font-size:0.8em;">додано</div>')
    if new is None and old is not None:
        parts.append('<div style="opacity:0.6;font-size:0.8em;">видалено</div>')
    return "".join(parts) or "—"


def _build_table(records):
    head = (
        "<tr>"
        + "".join(
            f'<th style="text-align:left;padding:6px 10px;'
            f'border-bottom:2px solid rgba(128,128,128,0.6);">{title}</th>'
            for title in ["Дата (UTC)", "Таблиця", "ID", "Поле", "Зміна", "Хто"]
        )
        + "</tr>"
    )
    rows = []
    for r in records:
        rows.append(
            "<tr>"
            f'<td style="{CELL}white-space:nowrap;">{_esc(r["changed_at"])}</td>'
            f'<td style="{CELL}">'
            f'{_esc(TABLE_LABELS.get(r["table_name"], r["table_name"]))}</td>'
            f'<td style="{CELL}">{_esc(r["record_id"])}</td>'
            f'<td style="{CELL}">{_esc(r["field_name"] or "—")}</td>'
            f'<td style="{CELL}">{_change_cell(r["old_value"], r["new_value"])}</td>'
            f'<td style="{CELL}">{_esc(r["changed_by"])}</td>'
            "</tr>"
        )
    return (
        '<div style="overflow-x:auto;">'
        '<table style="width:100%;border-collapse:collapse;font-size:0.95em;">'
        f"<thead>{head}</thead><tbody>{''.join(rows)}</tbody></table></div>"
    )


def show():
    st.title("Історія змін")

    tables = db.get_history_tables()
    if not tables:
        st.info("Історія поки порожня. Зміни з'являться після перших дій у базі.")
        return

    col1, col2, col3 = st.columns([2, 3, 1])
    with col1:
        table_pick = st.selectbox(
            "Таблиця",
            ["— усі —"] + tables,
            format_func=lambda t: t if t == "— усі —"
            else TABLE_LABELS.get(t, t),
        )
    with col2:
        query = st.text_input("Пошук за полем або значенням")
    with col3:
        limit = st.selectbox("Показати останніх", [100, 500, 1000], index=0)

    records = db.get_change_history(
        None if table_pick == "— усі —" else table_pick, limit
    )

    if query:
        q = query.casefold()
        records = [
            r for r in records
            if q in " ".join(
                [r["field_name"] or "", r["old_value"] or "", r["new_value"] or ""]
            ).casefold()
        ]

    st.caption(
        f"Записів: {len(records)}. Нове значення зверху (зеленим), "
        "старе під ним (закреслене). Час зберігається за UTC."
    )
    if not records:
        st.info("Нічого не знайдено.")
        return

    st.markdown(_build_table(records), unsafe_allow_html=True)