"""The bar above every page once a topic is open: its name, "I'm ready for the quiz" and "Start New Topic"."""

import streamlit as st

from ui import menu, state

# The quiz shortcut is for the pages where a learner is still studying.
PAGES_WITH_QUIZ_SHORTCUT = ("study", "ask")


def show_topic_bar() -> None:
    """Draw the topic name and the two buttons. Nothing is drawn before a topic is chosen."""
    if not st.session_state.session:
        return

    title_col, quiz_col, new_topic_col = st.columns([6, 3, 2], vertical_alignment="center")
    title_col.markdown(f"#### Topic Name - \U0001F4D8 {st.session_state.session['title']}")  # "####" = a smaller heading
    if st.session_state.step in PAGES_WITH_QUIZ_SHORTCUT:
        quiz_col.button(
            "I'm ready for the quiz →", key="ready_for_quiz", on_click=menu.navigate, args=("quiz",),
            use_container_width=True,
        )
    if new_topic_col.button("Start New Topic", type="primary", use_container_width=True):
        state.reset_state()
        st.rerun()
    st.divider()
