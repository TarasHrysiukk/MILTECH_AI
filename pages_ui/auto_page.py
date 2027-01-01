import streamlit as st

import auto_add


def show():
    st.title("Автододавання")
    st.caption("AI шукає в інтернеті та готує картки. У базу вони "
               "потраплять після вашого підтвердження в «Перевірці».")
    request = st.text_input("Що додати", placeholder="зенітні керовані ракети")
    limit = st.slider("Скільки нових зразків за раз", 1, 10, 3)
    if st.button("Додати", disabled=not request.strip()):
        with st.status("Працюю...", expanded=True) as status:
            try:
                auto_add.run(request.strip(), limit, st.write)
                status.update(label="Готово", state="complete")
            except Exception as error:
                st.error(str(error))
                status.update(label="Помилка", state="error")
