"""The "Previous Session" list in the sidebar: topics the learner studied before.

Every session is already saved by the backend (text, vector index, study pack, podcast), so opening
one only loads it again. Nothing is created a second time, so no AI or speech quota is used.
"""

import streamlit as st

from ui import api_client, state
from ui.api_client import ApiError


def show_previous_sessions() -> None:
    """List earlier materials (newest first); clicking one opens it on the Study page."""
    st.markdown("**Previous Session**")
    try:
        materials = api_client.list_materials()
    except ApiError:
        materials = []  # the sidebar already warns when the backend is down

    if not materials:
        st.caption("Topics you study will be listed here.")
        return

    open_id = st.session_state.session["session_id"] if st.session_state.session else None
    for material in materials:
        label = material["title"] if material["session_id"] != open_id else f"▶ {material['title']}"
        if st.button(label, key=f"open_{material['session_id']}", type="tertiary", use_container_width=True):
            open_session(material["session_id"])


def open_session(session_id: str) -> None:
    """Make an earlier material the current one and show its Study page."""
    try:
        info = api_client.get_session(session_id)
    except ApiError as error:
        st.error(error.message)
        return
    state.reset_state()  # the old quiz, chat and so on belonged to another material
    st.session_state.session = info
    state.go_to("study")
