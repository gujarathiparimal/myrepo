"""Screen 3: show the quiz one question at a time and capture the learner's answers (US-12).

A Streamlit gotcha that shapes this file: when a widget is not drawn in a run (for
example because we moved to the next question), Streamlit forgets its value. So we
copy every answer into our own dictionary, `st.session_state.answers`, and use
that dictionary as the source of truth.
"""

import streamlit as st

from ui import api_client, formatting, state, ui_config
from ui.api_client import ApiError

DIFFICULTY_BADGES = {"simple": ":green[SIMPLE]", "medium": ":orange[MEDIUM]", "complex": ":red[COMPLEX]"}


def render() -> None:
    st.header("Quiz")

    if st.session_state.quiz is None:
        show_start_screen()
        return

    quiz = st.session_state.quiz
    questions = quiz["questions"]
    index = st.session_state.current_question
    question = questions[index]

    formatting.show_grounding_label(quiz["grounding_label"])
    st.progress((index + 1) / len(questions), text=f"Question {index + 1} of {len(questions)}")
    show_question(question)
    show_navigation(questions, index)
    st.divider()
    show_progress_and_submit(questions)


# ---------- start ----------

def show_start_screen() -> None:
    st.write(
        "Test yourself with questions at three levels: "
        ":green[**Simple**] (recall facts), :orange[**Medium**] (apply and compare) and "
        ":red[**Complex**] (reason and combine ideas). Harder questions are worth more marks. "
        "You will meet multiple choice, fill-in-the-blank and short-answer questions."
    )
    session_id = st.session_state.session["session_id"]
    if st.button("Create my quiz", type="primary"):
        with st.spinner("Writing your questions..."):
            try:
                st.session_state.quiz = api_client.create_quiz(session_id)
            except ApiError as error:
                st.error(error.message)
                return
        st.session_state.answers = {}
        st.session_state.current_question = 0
        st.rerun()


# ---------- one question ----------

def widget_key(question_id: str) -> str:
    return f"answer_widget_{question_id}"


def show_question(question: dict) -> None:
    badge = DIFFICULTY_BADGES[question["difficulty"]]
    marks = f"{question['max_score']} mark" + ("s" if question["max_score"] != 1 else "")
    st.markdown(f"{badge} · {marks}")
    st.markdown(f"#### {formatting.escape_blank(question['question'])}")

    saved_answer = st.session_state.answers.get(question["id"])
    key = widget_key(question["id"])

    if question["type"] == "mcq":
        options = question["options"]
        choice = st.radio(
            "Choose one answer",
            options,
            index=options.index(saved_answer) if saved_answer in options else None,
            key=key,
            label_visibility="collapsed",
        )
        save_answer(question["id"], choice)
    elif question["type"] == "fill_blank":
        word = st.text_input(
            "Missing word",
            value=saved_answer or "",
            max_chars=ui_config.MAX_BLANK_CHARS,
            key=key,
            placeholder="Type the missing word or number",
            help="One word or a number (use digits). Capital letters do not matter, but the spelling must be exact.",
        )
        save_answer(question["id"], word)
    else:
        text = st.text_area(
            "Your answer",
            value=saved_answer or "",
            max_chars=ui_config.MAX_ANSWER_CHARS,
            height=150,
            key=key,
            placeholder="Write your answer in a few sentences...",
        )
        save_answer(question["id"], text)


def save_answer(question_id: str, value: str | None) -> None:
    """Remember an answer; an empty answer means "not answered"."""
    if value and value.strip():
        st.session_state.answers[question_id] = value
    else:
        st.session_state.answers.pop(question_id, None)


def capture_current_answer(question_id: str) -> None:
    """Save the value of the question on screen. Used by buttons, which run BEFORE the page is redrawn.

    When the learner types an answer and immediately clicks "Next", the new text is already in
    the widget's state but our dictionary has not seen it yet, so we copy it first.
    """
    save_answer(question_id, st.session_state.get(widget_key(question_id)))


def capture_visible_answer() -> None:
    """Save the answer of the question on screen, if the learner is on the quiz page.

    The sidebar menu calls this before it leaves the page, for the same reason the
    Next and Previous buttons call `capture_current_answer`.
    """
    quiz = st.session_state.quiz
    if st.session_state.step == "quiz" and quiz is not None:
        capture_current_answer(quiz["questions"][st.session_state.current_question]["id"])


# ---------- moving around ----------

def jump_to_question(target: int, current_question_id: str) -> None:
    capture_current_answer(current_question_id)
    st.session_state.current_question = target


def show_navigation(questions: list[dict], index: int) -> None:
    current_id = questions[index]["id"]
    previous_col, next_col = st.columns(2)
    previous_col.button(
        "← Previous",
        disabled=index == 0,
        on_click=jump_to_question,
        args=(index - 1, current_id),
        use_container_width=True,
    )
    next_col.button(
        "Next →",
        disabled=index == len(questions) - 1,
        on_click=jump_to_question,
        args=(index + 1, current_id),
        use_container_width=True,
    )


# ---------- overview and submit ----------

def show_progress_and_submit(questions: list[dict]) -> None:
    answers = st.session_state.answers
    current = st.session_state.current_question
    current_id = questions[current]["id"]
    answered_count = sum(1 for question in questions if question["id"] in answers)

    st.markdown(f"**Your progress:** {answered_count} of {len(questions)} answered. Click a number to jump to a question.")
    columns = st.columns(len(questions))
    for number, (column, question) in enumerate(zip(columns, questions)):
        mark = "✓" if question["id"] in answers else ""
        column.button(
            f"{number + 1}{mark}",
            key=f"jump_{number}",
            type="primary" if number == current else "secondary",
            on_click=jump_to_question,
            args=(number, current_id),
            use_container_width=True,
        )

    unanswered = len(questions) - answered_count
    if unanswered:
        st.warning(f"{unanswered} question(s) unanswered. They will score 0 if you submit now.")
    if st.button("Submit my answers", type="primary"):
        capture_current_answer(current_id)
        st.session_state.result = None  # make the results screen grade these answers
        state.go_to("results")
