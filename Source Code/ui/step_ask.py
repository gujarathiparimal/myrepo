"""The Ask page: chat with the tutor about the current material (US-22).

The conversation lives in `st.session_state.chat` (for this session only). Each new question is
sent together with the last few messages, so follow-ups like "why?" make sense to the tutor.
"""

import streamlit as st

from ui import api_client, formatting, ui_config
from ui.api_client import ApiError

# Shown under each tutor answer, depending on where the answer came from.
BASIS_NOTES = {
    "material": "Source",
    "general_knowledge": "From general knowledge",
    "not_in_material": "Not found in your material",
}


def render() -> None:
    st.header("Ask the tutor")
    session = st.session_state.session
    formatting.show_grounding_label(session["grounding_label"])
    st.caption(
        "Ask about anything you did not understand. Answers come from your material and show where they were found. "
        "If your material does not cover the question, the tutor says so."
    )

    # The input is handled BEFORE the messages are drawn, so the new answer appears in the same run.
    question = st.chat_input("Ask a question about your material...", max_chars=ui_config.MAX_CHAT_CHARS)
    if question:
        send_question(session["session_id"], question)

    if not st.session_state.chat:
        st.write("For example: *Explain the main idea in simple words*, or *What is the difference between ... and ...?*")
    for message in st.session_state.chat:
        show_message(message)

    if st.session_state.chat and st.button("Clear conversation"):
        st.session_state.chat = []
        st.rerun()


def send_question(session_id: str, question: str) -> None:
    """Send the question and add both messages to the conversation (only if the tutor answered)."""
    history = [
        {"role": message["role"], "text": message["text"]}
        for message in st.session_state.chat[-ui_config.CHAT_HISTORY_TURNS:]
    ]
    with st.spinner("Looking through your material..."):
        try:
            reply = api_client.ask_question(session_id, question, history)
        except ApiError as error:
            st.error(error.message)
            st.caption(f"Your question was not answered: “{question}”")
            return

    st.session_state.chat.append({"role": "user", "text": question})
    st.session_state.chat.append(
        {"role": "assistant", "text": reply["answer"], "basis": reply["basis"], "sources": reply["sources"]}
    )


def show_message(message: dict) -> None:
    with st.chat_message(message["role"]):
        st.markdown(message["text"])
        if message["role"] == "assistant":
            note = BASIS_NOTES[message["basis"]]
            if message["sources"]:
                note += ": " + ", ".join(message["sources"])
            st.caption(note)
