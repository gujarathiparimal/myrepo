"""The UI's memory between clicks.

Streamlit re-runs the whole script after every click. Anything we want to keep
(the session id, the study pack, the learner's answers...) lives in `st.session_state`.
This module keeps all those keys in one place.
"""

import streamlit as st

# Every key we use, with its starting value.
DEFAULTS = {
    "step": "input",  # which screen is shown: "input", "study", "quiz" or "results" (see ui/menu.py)
    "session": None,  # info returned by /api/ingest
    "study_pack": None,
    "podcast": None,
    "podcast_audio": None,  # the WAV bytes
    "quiz": None,  # the questions (no answers)
    "answers": {},  # question id -> the learner's answer
    "current_question": 0,
    "result": None,  # the graded results returned by /quiz/submit
    "chat": [],  # the conversation: {"role", "text", "basis", "sources"} for each message
}


def init_state() -> None:
    """Create any missing key (runs at the top of every script run)."""
    for key, value in DEFAULTS.items():
        if key not in st.session_state:
            # copy() so a new learner never shares the same dict or list object
            st.session_state[key] = value.copy() if isinstance(value, (dict, list)) else value


def reset_state() -> None:
    """Forget everything and go back to the first screen ("Start over")."""
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    init_state()


def start_new_quiz() -> None:
    """Forget the current quiz, answers and results but keep the study material (for "retake")."""
    st.session_state.quiz = None
    st.session_state.answers = {}
    st.session_state.current_question = 0
    st.session_state.result = None
    # Old answer boxes must not leak their text into the new quiz (new questions reuse ids q1, q2...).
    for key in [key for key in st.session_state.keys() if key.startswith("answer_widget_")]:
        del st.session_state[key]


def go_to(step: str) -> None:
    """Show another screen."""
    st.session_state.step = step
    st.rerun()
