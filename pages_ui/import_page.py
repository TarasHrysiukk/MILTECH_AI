"""Додавання техніки за списком назв з Excel."""
import json
import re

import streamlit as st
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

import ai_client
import auto_add
import db
import search_client

# Тут пам'ятаємо, що вже пробували (папка backups не потрапляє в Git)
PROGRESS = db.BASE_DIR / "backups" / "import_progress.json"


def _key(text):
    """«IRIS-T SLM» та «iris t slm» вважаємо однаковими."""
    return re.sub(r"[\W_]+", "", str(text).casefold())


def _known_keys():
    keys = set()
    for item in db.get_equipment():
        keys.add(_key(db.equipment_label(item, with_range=False)))
        keys.add(_key(item["name"]))
    return keys


def _load_progress():
    try:
        return json.loads(PROGRESS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save_progress(done):
    PROGRESS.parent.mkdir(exist_ok=True)
    PROGRESS.write_text(json.dumps(done, ensure_ascii=False, indent=1),
                        encoding="utf-8")


def read_names(rows, column, skip_first):
    """Унікальні назви зі стовпця; порожні та самі числа пропускаємо."""
    names = {}
    for row in rows[1 if skip_first else 0:]:
        value = row[column] if column < len(row) else None
        name = " ".join(str(value or "").split())
        if re.search(r"[^\W\d_]", name):  # є хоча б одна літера
            names.setdefault(_key(name), name)
    return list(names.values())


def add_names(names, report):
    """Додає назви по черзі та запам'ятовує результат кожної."""
    auto_add.backup()
    done = _load_progress()
    with db.get_connection() as conn:
        start = conn.execute(
            "SELECT COALESCE(MAX(id), 0) FROM change_history").fetchone()[0]
    try:
        for name in names:
            try:
                _, message, _ = auto_add.add_one(name)
            except (ai_client.AIError, search_client.SearchError) as error:
                report(f"Зупинено: {error}")
                break
            except Exception as error:
                report(f"{name}: помилка ({error})")
                continue
            report(f"{name}: {message}")
            done[_key(name)] = message
            _save_progress(done)
    finally:
        with db.get_connection() as conn:
            conn.execute("UPDATE change_history SET changed_by = 'ai' "
                         "WHERE id > ?", (start,))


def show():
    st.title("Імпорт з Excel")
    st.warning(
        "**Лише файли .xlsx.** Якщо у вас .xls або .xlsb, відкрийте файл в "
        "Excel → «Зберегти як» → «Книга Excel (*.xlsx)».\n\n"
        "Назви з файлу надсилаються до зовнішнього AI та пошуку. У списку "
        "мають бути **тільки назви з відкритих джерел**, без кількостей, "
        "підрозділів, місць та іншої службової інформації."
    )

    # Замість стандартного напису біля кнопки Upload показуємо свій
    st.html("""<style>
    [data-testid='stFileUploaderDropzoneInstructions'] > * {display: none;}
    [data-testid='stFileUploaderDropzoneInstructions']::after {
        content: "Excel-файл до 200 МБ";
        opacity: 0.6;
    }
    </style>""")
    upload = st.file_uploader("Файл зі списком назв",
                              type=["xlsx", "xls", "xlsb"])
    if not upload:
        return
    if not upload.name.lower().endswith(".xlsx"):
        st.error("Це не .xlsx. Збережіть файл у форматі «Книга Excel (*.xlsx)» "
                 "і завантажте знову.")
        return
    try:
        book = load_workbook(upload, read_only=True, data_only=True)
        sheet = st.selectbox("Аркуш", book.sheetnames)
        rows = list(book[sheet].iter_rows(values_only=True))
    except Exception as error:
        st.error(f"Не вдалося прочитати файл: {error}")
        return
    width = max((len(row) for row in rows), default=0)
    if not width:
        st.info("Аркуш порожній.")
        return

    def column_title(number):
        examples = [str(row[number]) for row in rows[:6]
                    if number < len(row) and row[number] not in (None, "")]
        return f"{get_column_letter(number + 1)}: {', '.join(examples[:3])[:60]}"

    column = st.selectbox("Стовпець із назвами", range(width),
                          format_func=column_title)
    skip_first = st.checkbox("Перший рядок це заголовок", value=True)
    names = read_names(rows, column, skip_first)
    if not names:
        st.info("У цьому стовпці назв не знайдено.")
        return

    known, done = _known_keys(), _load_progress()
    new = [n for n in names if _key(n) not in known]
    st.write(f"Назв у файлі: **{len(names)}**, уже є в базі: "
             f"**{len(names) - len(new)}**, нових: **{len(new)}**")
    if not new:
        st.success("Усі назви вже є в базі.")
        return

    st.caption("Зніміть галочки з того, що додавати не треба. Уже опрацьовані "
               "назви показані без галочки з результатом.")
    select_all = st.checkbox("Виділити всі", value=True)
    table = st.data_editor(
        [{"Додати": select_all and _key(n) not in done, "Назва": n,
          "Минулий результат": done.get(_key(n), "")} for n in new],
        disabled=["Назва", "Минулий результат"],
        hide_index=True, width="stretch",
        key=f"import_{upload.file_id}_{sheet}_{column}_{skip_first}_{len(new)}"
            f"_{select_all}",
    )
    selected = [row["Назва"] for row in table if row["Додати"]]
    limit = st.slider("Скільки назв опрацювати за раз", 1, 20, 5)
    batch = selected[:limit]
    checked = st.checkbox("У списку лише назви з відкритих джерел")
    if st.button(f"Додати ({len(batch)})", type="primary",
                 disabled=not (batch and checked)):
        with st.status("Працюю...", expanded=True) as status:
            try:
                add_names(batch, st.write)
                status.update(label="Готово", state="complete")
            except Exception as error:
                st.error(str(error))
                status.update(label="Помилка", state="error")
        st.button("Оновити список")
