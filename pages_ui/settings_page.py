import streamlit as st

import ai_client
import search_client


def _flash(kind, text):
    st.session_state["ai_flash"] = (kind, text)


def _show_flash():
    flash = st.session_state.pop("ai_flash", None)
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

    name_filter = st.text_input(
        "Фільтр за назвою (наприклад flash або 3)",
        value="flash", key=f"filter_{pick}",
    )
    if st.button("Показати доступні моделі"):
        st.session_state.pop("model_check", None)
        try:
            models = ai_client.list_models(pick)
            if name_filter:
                models = [m for m in models
                          if name_filter.casefold() in m.casefold()]
            st.session_state["model_list"] = models
        except ai_client.AIError as error:
            st.session_state["model_list"] = []
            st.error(str(error))

    models = st.session_state.get("model_list")
    if models:
        st.caption(f"Знайдено моделей: {len(models)}")

        if st.button("Перевірити, які з них відповідають (перші 10)"):
            to_check = models[:10]
            results = []
            progress = st.progress(0.0)
            for n, model_name in enumerate(to_check):
                try:
                    ai_client.chat(
                        "Відповідай одним словом.", "Скажи: ок",
                        provider_name=pick, model_override=model_name,
                        attempts=1,
                    )
                    results.append({"Модель": model_name,
                                    "Результат": "працює"})
                except ai_client.AIError as error:
                    results.append({"Модель": model_name,
                                    "Результат": str(error)})
                progress.progress((n + 1) / len(to_check))
            st.session_state["model_check"] = results

        check = st.session_state.get("model_check")
        if check:
            st.dataframe(check, use_container_width=True, hide_index=True)

        current = provider.get("model") or ""
        chosen = st.selectbox(
            "Оберіть модель зі списку", models,
            index=models.index(current) if current in models else 0,
        )
        if st.button("Зберегти обрану модель"):
            ai_client.set_model(pick, chosen)
            _flash("ok", f"Збережено модель: {chosen}")
            st.rerun()
    elif models is not None:
        st.info("Список порожній.")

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
    st.info("Резервне копіювання буде реалізовано на етапі 13.")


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