"""Small helpers for showing text.

Streamlit reads underscores as Markdown (_italic_, ___ line). A fill-in-the-blank question
contains a run of underscores, so it must be escaped to show up as written.
"""

import streamlit as st

BLANK = "_____"  # the backend always writes a blank in exactly this form


def escape_blank(text: str) -> str:
    """Escape the blank so Markdown shows five underscores instead of formatting the text."""
    return text.replace(BLANK, "\\_" * len(BLANK))


def show_grounding_label(label: str) -> None:
    """Show where the content comes from (the uploaded document, or general knowledge).

    The label is a guardrail: the learner must always be able to tell the two apart. It is a small
    note rather than a big box, so it does not take up space on the page.
    """
    st.caption(f"ℹ️ {label}")
