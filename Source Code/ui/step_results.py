"""Screen 4: grade the answers and show the results (US-14).

The browser sends the answers to the backend, which grades them and returns the score,
the correct answers and the explanations. This screen only displays what comes back.
"""

import streamlit as st

from ui import api_client, formatting, state
from ui.api_client import ApiError

VERDICT_ICONS = {"correct": "✅", "partial": "\U0001F7E1", "incorrect": "❌", "unanswered": "⚪"}
VERDICT_LABELS = {"correct": "Correct", "partial": "Partly correct", "incorrect": "Incorrect", "unanswered": "Not answered"}
LEVEL_NAMES = {"simple": "Simple", "medium": "Medium", "complex": "Complex"}

# Percentage -> encouraging message (checked from the highest limit down).
MESSAGES = [
    (80, "Excellent work! You have a strong grasp of this material."),
    (50, "Good effort. Review the questions marked below to close the gaps."),
    (0, "Keep going. Read the explanations below, revisit the study pack, then try a new quiz."),
]


def render() -> None:
    st.header("Results")
    quiz = st.session_state.quiz
    if quiz is None:
        st.warning("There is no quiz yet. Go back and create one.")
        return

    if st.session_state.result is None:
        if not grade_answers():
            return

    result = st.session_state.result
    show_summary(result)
    st.divider()
    show_breakdown(result["breakdown"])
    st.divider()
    show_questions(result["questions"])
    st.divider()
    show_next_steps()


def grade_answers() -> bool:
    """Send the answers for grading. Returns False (after showing the problem) if it failed."""
    session_id = st.session_state.session["session_id"]
    with st.spinner("Marking your answers..."):
        try:
            st.session_state.result = api_client.submit_quiz(session_id, st.session_state.answers)
        except ApiError as error:
            st.error(error.message)
            st.caption("Your answers are safe. You can try again or go back to the quiz.")
            retry_col, back_col = st.columns(2)
            if retry_col.button("Try again", type="primary", use_container_width=True):
                st.rerun()
            if back_col.button("Back to the quiz", use_container_width=True):
                state.go_to("quiz")
            return False
    return True


def encouragement(percentage: float) -> str:
    for limit, message in MESSAGES:
        if percentage >= limit:
            return message
    return MESSAGES[-1][1]


def show_summary(result: dict) -> None:
    formatting.show_grounding_label(result["grounding_label"])
    score_col, percent_col = st.columns(2)
    score_col.metric("Your score", f"{result['total_score']} / {result['total_marks']}")
    percent_col.metric("Percentage", f"{result['percentage']:.0f}%")
    st.progress(min(result["percentage"] / 100, 1.0))
    st.write(encouragement(result["percentage"]))


def show_breakdown(breakdown: list[dict]) -> None:
    st.subheader("Score by level")
    columns = st.columns(len(breakdown))
    for column, level in zip(columns, breakdown):
        count = level["question_count"]
        column.metric(
            f"{LEVEL_NAMES[level['difficulty']]} ({count} question{'s' if count != 1 else ''})",
            f"{level['score']} / {level['max_score']}",
        )


def show_questions(questions: list[dict]) -> None:
    st.subheader("Question by question")
    for number, question in enumerate(questions, start=1):
        icon = VERDICT_ICONS[question["verdict"]]
        title = (
            f"{icon} Q{number} · {LEVEL_NAMES[question['difficulty']]} · "
            f"{question['score']}/{question['max_score']} · {VERDICT_LABELS[question['verdict']]}"
        )
        # Open the ones that need attention; correct answers stay collapsed.
        with st.expander(title, expanded=question["verdict"] != "correct"):
            show_one_question(question)


def show_one_question(question: dict) -> None:
    st.markdown(f"**{formatting.escape_blank(question['question'])}**")
    st.markdown("**Your answer:** " + (question["learner_answer"] or "_(not answered)_"))
    st.markdown("**Correct answer:** " + question["correct_answer"])
    st.markdown("**Feedback:** " + question["feedback"])

    if question["type"] == "short_answer" and question["learner_answer"]:
        for point in question["met_key_points"]:
            st.markdown(f"- ✅ {point}")
        for point in question["missed_key_points"]:
            st.markdown(f"- ❌ Missing: {point}")

    st.markdown("**Why:** " + question["explanation"])
    if question["source_refs"]:
        st.caption("Source: " + ", ".join(question["source_refs"]))


def show_next_steps() -> None:
    retake_col, restart_col = st.columns(2)
    if retake_col.button("Retake with new questions", type="primary", use_container_width=True):
        state.start_new_quiz()
        state.go_to("quiz")
    if restart_col.button("Start over with new material", use_container_width=True):
        state.reset_state()
        st.rerun()
