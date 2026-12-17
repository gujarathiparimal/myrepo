"""The sidebar menu (US-21): Add Content / Study / Ask / Quiz.

Adding content (upload or topic) is separate from learning, so a demo can load the material
first and then spend its time on the learning pages. The pages after "Add Content" stay
locked until content is ready; then the learner can move freely and nothing is lost.
"""

import streamlit as st

from ui import step_quiz

# (page id, label). The page id is also the value stored in st.session_state.step.
# Ask comes before Quiz because a learner may want to clear a doubt before taking the quiz.
MENU_ITEMS = [("input", "Add Content"), ("study", "Study"), ("ask", "Ask"), ("quiz", "Quiz")]

# The results screen belongs to the Quiz page, so the Quiz menu item stays highlighted there.
MENU_PAGE_OF_STEP = {"input": "input", "study": "study", "quiz": "quiz", "results": "quiz", "ask": "ask"}


def navigate(page: str) -> None:
    """Switch page. Runs as a button callback, i.e. BEFORE the page is drawn again."""
    # If the learner leaves the quiz, keep what they typed on the question that is on screen.
    step_quiz.capture_visible_answer()
    if page == "quiz" and st.session_state.result is not None:
        page = "results"  # the quiz was already submitted, so show the marks
    st.session_state.step = page


def show_menu() -> None:
    """Draw one button per page; the current page is highlighted."""
    current_page = MENU_PAGE_OF_STEP[st.session_state.step]
    content_ready = st.session_state.session is not None

    for page, label in MENU_ITEMS:
        st.button(
            label,
            key=f"menu_{page}",
            type="primary" if page == current_page else "secondary",
            disabled=page != "input" and not content_ready,
            on_click=navigate,
            args=(page,),
            use_container_width=True,
        )
    if not content_ready:
        st.caption("Add your content first to unlock the other pages.")
