"""Перенесення довгого тексту в усіх таблицях st.dataframe."""
import streamlit as st

MAX_WIDTH = 300  # ширший текст переноситься на новий рядок
ROW_HEIGHT = 68  # вміщує до трьох рядків тексту
TABLE_HEIGHT = 600

# Зберігаємо оригінал один раз, бо main.py виконується при кожній дії
if not hasattr(st, "_original_dataframe"):
    st._original_dataframe = st.dataframe


def _dataframe(data, *args, **kwargs):
    if isinstance(data, list) and data and isinstance(data[0], dict):
        config = dict(kwargs.get("column_config") or {})
        wrap = False
        for column in data[0]:
            if column in config:  # налаштоване на сторінці не чіпаємо
                continue
            lengths = sorted(len(str(row.get(column, ""))) for row in data)
            # Беремо типову довжину (9 з 10 записів), а не найдовшу,
            # щоб один довгий текст не розтягував усю таблицю
            typical = max(len(str(column)), lengths[int(len(lengths) * 0.9)])
            # приблизно 8 пікселів на символ
            width = min(max(typical * 8 + 24, 80), MAX_WIDTH)
            wrap = wrap or lengths[-1] * 8 > width - 16
            config[column] = st.column_config.Column(width=width)
        kwargs["column_config"] = config
        if wrap:
            # Однакова невелика висота: перенесення вмикається понад 64 px
            kwargs.setdefault("row_height", ROW_HEIGHT)
            if len(data) > 7:
                kwargs.setdefault("height", TABLE_HEIGHT)
    return st._original_dataframe(data, *args, **kwargs)


st.dataframe = _dataframe
