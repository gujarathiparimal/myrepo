"""The learner-facing web app (Streamlit).

Run from the "Source Code" folder, with the backend already running:
    streamlit run ui/streamlit_app.py

Streamlit runs this whole file again after every click; `st.session_state`
(see ui/state.py) is what remembers things in between.

Screen layout (top to bottom, left to right):
    header bar            app title + date/time in IST            (ui/header.py)
    sidebar               menu, previous sessions, backend status (ui/menu.py, ui/previous_sessions.py)
    topic bar             topic name, quiz shortcut, new topic    (ui/topic_bar.py)
    page                  the screen of the chosen menu item      (ui/step_*.py)
"""

import sys
from pathlib import Path

# Streamlit puts the script's own folder (ui/) on the import path, not "Source Code".
# Adding "Source Code" lets us write `from ui import ...` in every UI file.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st  # noqa: E402

from ui import (  # noqa: E402
    api_client, header, menu, previous_sessions, state, step_ask, step_input, step_quiz, step_results,
    step_study, topic_bar, ui_config,
)

# Which screen to draw for each value of st.session_state.step.
SCREENS = {
    "input": step_input.render,
    "study": step_study.render,
    "quiz": step_quiz.render,
    "results": step_results.render,
    "ask": step_ask.render,
}

# Left-aligned plain-text buttons for the previous-session list.
SIDEBAR_STYLE = """
<style>
section[data-testid="stSidebar"] button[data-testid="stBaseButton-tertiary"] > div {
    justify-content: flex-start;
}
section[data-testid="stSidebar"] button[data-testid="stBaseButton-tertiary"] p {
    text-align: left;
}
</style>
"""


def show_sidebar() -> None:
    with st.sidebar:
        menu.show_menu()
        st.divider()
        previous_sessions.show_previous_sessions()
        st.divider()
        # The connection status is small and at the bottom: it only matters when something is wrong.
        if api_client.check_health():
            st.caption("\U0001F7E2 Backend connected")
        else:
            st.error(f"Backend not reachable at {ui_config.API_BASE_URL}", icon="⚠️")
            st.code("uvicorn app.main:app", language="bash")


def main() -> None:
    st.set_page_config(page_title="Personalized Tutor", page_icon="\U0001F393", layout="wide")
    st.html(SIDEBAR_STYLE)
    header.show_header()
    state.init_state()
    show_sidebar()
    topic_bar.show_topic_bar()
    SCREENS[st.session_state.step]()


main()
