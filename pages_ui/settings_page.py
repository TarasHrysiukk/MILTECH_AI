from datetime import datetime

import streamlit as st

import ai_client
import backup_tools
import search_client


def _flash(kind, text, tab="ai"):
    st.session_state[f"{tab}_flash"] = (kind, text)


def _show_flash(tab="ai"):
    flash = st.session_state.pop(f"{tab}_flash", None)
    if flash:
        kind, text = flash
        (st.success if kind == "ok" else st.error)(text)


def _tab_ai():
    _show_flash()

    try:
        config = ai_client.load_config()
    except ai_client.AIError as error:
        st.error(str(error))
        return

    names = list(config["providers"])
    labels = {n: config["providers"][n].get("label", n) for n in names}
    active = config.get("active")

    st.subheader("Провайдер AI")
    pick = st.selectbox(
        "Провайдер",
        names,
        index=names.index(active) if active in names else 0,
        format_func=lambda n: labels[n],
    )
    provider = config["providers"][pick]

    if pick == active:
        st.caption("Цей провайдер зараз активний.")
    elif st.button("Зробити активним"):
        ai_client.set_active(pick)
        st.rerun()

    st.write(f"Адреса: `{provider['base_url']}`")
    if ai_client.has_key(provider):
        st.success(f"Ключ {provider['api_key_env']} знайдено у файлі .env.")
    else:
        st.error(
            f"Ключ {provider['api_key_env']} не знайдено. "
            "Додайте його у файл .env у корені проєкту."
        )

    # --- Модель ---
    st.subheader("Модель")
    st.write(
        f"Зараз використовується: **{provider.get('model') or 'не вказано'}**"
    )

    if st.button("Перевірити моделі (кілька хвилин)"):
        try:
            skip = ("image", "tts", "audio", "live", "embedding",
                    "robotics", "omni")
            models = [m for m in ai_client.list_models(pick)
                      if "flash" in m and not any(w in m for w in skip)]
            working = []
            progress = st.progress(0.0)
            for n, model_name in enumerate(models):
                progress.progress(n / len(models), text=model_name)
                try:
                    ai_client.chat(
                        "Відповідай одним словом.", "Скажи: ок",
                        provider_name=pick, model_override=model_name,
                        attempts=1, timeout=30,
                    )
                    working.append(model_name)
                except ai_client.AIError:
                    pass
            progress.empty()
            if working:
                ai_client.set_working(pick, working)
                st.rerun()
            else:
                st.error("Жодна модель не відповіла. Спробуйте пізніше.")
        except ai_client.AIError as error:
            st.error(str(error))

    models = provider.get("working", [])
    if not models:
        st.info("Натисніть перевірку, щоб побачити робочі моделі.")
    else:
        current = provider.get("model") or ""
        chosen = st.selectbox(
            "Робочі моделі", models,
            index=models.index(current) if current in models else 0,
        )
        if st.button("Зберегти обрану модель"):
            ai_client.set_model(pick, chosen)
            _flash("ok", f"Збережено модель: {chosen}")
            st.rerun()

    with st.expander("Ввести назву моделі вручну"):
        manual = st.text_input("Назва моделі",
                               value=provider.get("model", ""),
                               key=f"model_{pick}")
        if st.button("Зберегти введену назву"):
            ai_client.set_model(pick, manual)
            _flash("ok", f"Збережено модель: {manual}")
            st.rerun()

    # --- Перевірка ---
    st.subheader("Перевірка відповіді")
    question = st.text_area(
        "Тестове запитання",
        value="Відповідай одним словом: ок.",
    )
    if st.button("Надіслати в AI"):
        with st.spinner("Чекаю відповідь..."):
            try:
                answer = ai_client.chat(
                    "Ти помічник. Відповідай коротко, українською.",
                    question,
                    provider_name=pick,
                )
                st.success("AI відповів:")
                st.write(answer)
            except ai_client.AIError as error:
                st.error(str(error))

def _tab_search():
    st.subheader("Пошук в інтернеті")

    names = list(search_client.PROVIDERS)
    active = search_client.get_active()
    pick = st.selectbox(
        "Провайдер пошуку",
        names,
        index=names.index(active),
        format_func=lambda n: search_client.PROVIDERS[n],
    )
    if pick == active:
        st.caption("Цей провайдер зараз активний.")
    elif st.button("Зробити активним", key="search_set_active"):
        search_client.set_active(pick)
        st.rerun()

    if pick == "tavily":
        if search_client.tavily_key():
            st.success("Ключ TAVILY_API_KEY знайдено у файлі .env.")
        else:
            st.warning(
                "Ключ TAVILY_API_KEY не знайдено. Зареєструйтесь на "
                "tavily.com, скопіюйте ключ і додайте у файл .env рядок "
                "TAVILY_API_KEY=ваш_ключ"
            )

    st.markdown("**Тестовий пошук**")
    query = st.text_input("Запит", value="IRIS-T SLM Diehl Defence",
                          key="search_query")
    domains_text = st.text_input(
        "Обмежити сайтами (через кому, необов'язково)",
        placeholder="sipri.org, diehl.com",
        key="search_domains",
    )
    if st.button("Шукати"):
        domains = [d.strip() for d in domains_text.split(",") if d.strip()]
        with st.spinner("Шукаю..."):
            try:
                st.session_state["search_results"] = search_client.search(
                    query, provider=pick, domains=domains or None
                )
                st.session_state["search_text"] = None
            except search_client.SearchError as error:
                st.session_state["search_results"] = []
                st.error(str(error))

    results = st.session_state.get("search_results")
    if results:
        st.dataframe(
            [
                {"Заголовок": r["title"], "Посилання": r["url"],
                 "Фрагмент": r["snippet"]}
                for r in results
            ],
            use_container_width=True,
            hide_index=True,
            column_config={
                "Посилання": st.column_config.LinkColumn("Посилання"),
            },
        )

        urls = [r["url"] for r in results]
        url_pick = st.selectbox("Завантажити текст сторінки", urls)
        if st.button("Завантажити текст"):
            with st.spinner("Завантажую..."):
                try:
                    st.session_state["search_text"] = (
                        url_pick, search_client.fetch_text(url_pick)
                    )
                except search_client.SearchError as error:
                    st.session_state["search_text"] = None
                    st.error(str(error))

        loaded = st.session_state.get("search_text")
        if loaded:
            loaded_url, text = loaded
            st.caption(f"Отримано символів: {len(text)} (з {loaded_url})")
            st.text_area("Текст сторінки", value=text[:3000], height=300)
    elif results is not None and "search_results" in st.session_state:
        st.info("Нічого не знайдено.")

def _tab_backup():
    _show_flash("backup")
    st.subheader("Резервні копії")
    if st.button("Створити копію"):
        _flash("ok", f"Створено: {backup_tools.create_manual().name}",
               "backup")
        st.rerun()

    files = backup_tools.list_backups()
    if not files:
        st.info("Копій ще немає.")
        return

    st.subheader("Відновлення")
    pick = st.selectbox(
        "Копія", files,
        format_func=lambda p: "{}  ({:%d.%m.%Y %H:%M})".format(
            p.name, datetime.fromtimestamp(p.stat().st_mtime)),
    )
    st.warning("Усі зміни, зроблені після цієї копії, зникнуть з бази. "
               "Перед відновленням поточна база теж буде збережена.")
    confirm = st.checkbox("Так, відновити", key=f"restore_{pick.name}")
    if st.button("Відновити базу", disabled=not confirm):
        ok, message = backup_tools.restore(pick)
        _flash("ok" if ok else "error", message, "backup")
        st.rerun()


def show():
    st.title("Налаштування та резервне копіювання")
    tab_ai, tab_search, tab_backup = st.tabs(
        ["AI-провайдер", "Пошук в інтернеті", "Резервне копіювання"]
    )
    with tab_ai:
        _tab_ai()
    with tab_search:
        _tab_search()
    with tab_backup:
        _tab_backup()