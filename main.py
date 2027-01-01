from pathlib import Path

import streamlit as st
import wide_tables  # ширші стовпці в усіх таблицях

from db import init_db, list_tables
from pages_ui import (
    home_page,
    assistant_page,
    import_page,
    auto_page,
    categories_page,
    compare_page,
    equipment_page,
    history_page,
    manufacturers_page,
    reports_page,
    review_page,
    settings_page,
    sources_page,
)

# Папка проєкту визначається автоматично, без шляху D:\... у коді
BASE_DIR = Path(__file__).resolve().parent

st.set_page_config(page_title="MILTECH AI", page_icon="🛡️", layout="wide")

init_db()

def placeholder(title):
    """Заглушка для розділів, які ще не реалізовано."""
    def page():
        st.title(title)
        st.info("Цей розділ буде реалізовано на одному з наступних етапів.")
    return page


navigation = st.navigation(
    {
        "": [
           st.Page(home_page.show, title="Головна сторінка", icon="🏠",
                    url_path="home", default=True),
        ],
        "AI-ПОМІЧНИК": [
            st.Page(auto_page.show, title="Автододавання", icon="✨",
                    url_path="auto"),
            st.Page(import_page.show, title="Імпорт з Excel",
                    icon="📥", url_path="import"),
            st.Page(review_page.show, title="Перевірка",
                    icon="✅", url_path="review"),        
            st.Page(assistant_page.show, title="AI-асистент",
                    icon="🤖", url_path="assistant"),
            st.Page(compare_page.show, title="Порівняння техніки",
                    icon="⚖️", url_path="compare"),
            st.Page(reports_page.show, title="Excel-звіти",
                    icon="📊", url_path="reports"),
        ],
        "БАЗА ДАНИХ": [
            st.Page(equipment_page.show,
                    title="База військової техніки", icon="🛡️",
                    url_path="equipment"),
            st.Page(categories_page.show, title="Категорії", icon="🗂️",
                    url_path="categories"),
            st.Page(manufacturers_page.show, title="Виробники", icon="🏭",
                    url_path="manufacturers"),
            st.Page(sources_page.show, title="Джерела інформації",
                    icon="📚", url_path="sources"),
        ],
        "СИСТЕМА": [
            st.Page(history_page.show, title="Історія змін", icon="🕘",
                    url_path="history"),
           st.Page(settings_page.show,
                    title="Налаштування та резервне копіювання", icon="⚙️",
                    url_path="settings"),
        ],
    }
)
navigation.run()