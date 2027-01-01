"""Перевірка карток від AI: переглянути, виправити, додати або видалити."""
import streamlit as st

import db
import drafts

EMPTY = "— (не вказано)"

# Назви полів так, як вони підписані у формі
FIELD_TITLES = {
    "name": "Назва", "modification": "Модифікація", "category": "Категорія",
    "type": "Тип", "purpose": "Призначення", "manufacturer": "Виробник",
    "manufacturer_id": "Виробник",
    "manufacturer_country": "Країна виробника",
    "origin_country": "Країна походження",
    "year_developed": "Рік розробки", "year_adopted": "Рік прийняття",
    "max_range_km": "Дальність, км", "caliber": "Калібр",
    "specifications": "Характеристики", "operators": "Країни-оператори",
    "cost": "Вартість", "currency": "Валюта",
}


def _flash(ok, message):
    st.session_state["review_flash"] = (ok, message)


def _form(draft):
    """Поля картки. Повертає (картка з форми, натиснута дія)."""
    def key(name):
        return f"draft{draft['id']}_{name}"

    def text(column, title, field):
        value = column.text_input(title, value=draft.get(field) or "",
                                  key=key(field))
        return value.strip() or None

    def number(column, title, field, kind):
        value = column.number_input(
            f"{title} (0 = невідомо)", min_value=kind(0),
            value=kind(draft.get(field) or 0), key=key(field))
        return value or None

    card = dict(draft)
    with st.form(key("form")):
        a, b = st.columns(2)
        card["name"] = text(a, "Назва", "name") or ""
        card["modification"] = text(b, "Модифікація", "modification")

        categories = [EMPTY] + [c["name"] for c in db.get_categories()
                                if c["parent_id"] is None]
        current = draft.get("category")
        if current and current not in categories:
            categories.append(current)
        a, b = st.columns(2)
        pick = a.selectbox("Категорія", categories, key=key("category"),
                           index=categories.index(current) if current else 0)
        card["category"] = None if pick == EMPTY else pick
        card["type"] = text(b, "Тип", "type")
        card["purpose"] = text(st, "Призначення", "purpose")

        a, b, c = st.columns(3)
        card["manufacturer"] = text(a, "Виробник", "manufacturer")
        card["manufacturer_country"] = text(b, "Країна виробника",
                                            "manufacturer_country")
        card["origin_country"] = text(c, "Країна походження",
                                      "origin_country")
        a, b, c, d = st.columns(4)
        card["year_developed"] = number(a, "Рік розробки",
                                        "year_developed", int)
        card["year_adopted"] = number(b, "Рік прийняття",
                                      "year_adopted", int)
        card["max_range_km"] = number(c, "Дальність, км",
                                      "max_range_km", float)
        card["caliber"] = text(d, "Калібр", "caliber")
        card["specifications"] = st.text_area(
            "Характеристики", value=draft.get("specifications") or "",
            key=key("specifications"))
        operators = st.text_input(
            "Країни-оператори (через кому)",
            value=", ".join(draft.get("operators") or []), key=key("operators"))
        card["operators"] = [o.strip() for o in operators.split(",")
                             if o.strip()]
        a, b, c = st.columns(3)
        card["cost"] = number(a, "Вартість", "cost", float)
        card["currency"] = text(b, "Валюта", "currency") or ""
        statuses = list(db.VERIFICATION_STATUSES)
        card["verification_status"] = c.selectbox(
            "Статус", statuses, key=key("status"),
            index=statuses.index(draft["verification_status"]),
            format_func=db.VERIFICATION_STATUSES.get)

        a, b = st.columns(2)
        approve = a.form_submit_button("✅ Додати в базу", type="primary")
        save = b.form_submit_button("💾 Зберегти чернетку")

    # Якщо значення виправлено вручну, джерело AI його вже не підтверджує
    card["facts"] = {f: n for f, n in draft.get("facts", {}).items()
                     if card.get(f) == draft.get(f)}
    return card, "approve" if approve else "save" if save else None


def show():
    st.title("Перевірка")
    flash = st.session_state.pop("review_flash", None)
    if flash:
        (st.success if flash[0] else st.error)(flash[1])

    pending = drafts.all_drafts()
    if not pending:
        st.info("Немає карток на перевірку.")
        return
    st.caption(f"Чекають на перевірку: {len(pending)}")

    by_id = {d["id"]: d for d in pending}
    draft_id = st.selectbox("Картка", list(by_id),
                            format_func=lambda i: drafts.label(by_id[i]))
    draft = by_id[draft_id]

    st.markdown("**Джерела** (відкрийте та звірте дані):")
    for number, source in draft.get("sources", {}).items():
        fields = [FIELD_TITLES.get(field, field)
                  for field, numbers in draft.get("facts", {}).items()
                  if int(number) in numbers]
        used = ", ".join(dict.fromkeys(fields)) or "не прив'язане до поля"
        st.markdown(
            f"- [{source['title'] or source['url']}]({source['url']}) - {used}")

    card, action = _form(draft)
    if action == "approve":
        ok, message = drafts.approve(draft_id, card)
        if not ok:
            drafts.update(draft_id, card)
        _flash(ok, message)
        st.rerun()
    if action == "save":
        drafts.update(draft_id, card)
        _flash(True, "Чернетку збережено.")
        st.rerun()

    if st.button("🗑️ Видалити картку", key=f"delete_draft_{draft_id}"):
        drafts.delete(draft_id)
        _flash(True, "Картку видалено, у базу вона не потрапила.")
        st.rerun()
