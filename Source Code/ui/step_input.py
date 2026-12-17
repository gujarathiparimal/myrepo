"""Screen 1: the learner gives us their study material (a file, a topic, or both)."""

import streamlit as st

from ui import api_client, formatting, state, ui_config
from ui.api_client import ApiError

SOURCE_KINDS = {"pdf": "PDF file", "docx": "Word document", "image": "Image", "topic": "Topic"}


def render() -> None:
    st.header("Add your study material")

    # Once the material is ready, show a summary and a way forward instead of the form.
    if st.session_state.session:
        show_ready_summary(st.session_state.session)
        return

    st.write(
        "Upload a PDF, a Word document or a photo/scan of your notes, **or** type a topic or chapter name. "
        "If you give both, your file is used as the source."
    )
    with st.form("material_form"):
        uploaded_file = st.file_uploader(
            f"Study file (PDF, DOCX, PNG, JPG, JPEG - up to {ui_config.MAX_UPLOAD_MB} MB)",
            help="Not sure what to upload? Try a chapter of a textbook or a photo of your class notes.",
        )
        topic = st.text_input(
            "Topic or chapter name",
            max_chars=ui_config.MAX_TOPIC_CHARS,
            placeholder="e.g. Photosynthesis",
        )
        submitted = st.form_submit_button("Prepare my study material", type="primary")

    if not submitted:
        return

    file_name = uploaded_file.name if uploaded_file else None
    file_bytes = uploaded_file.getvalue() if uploaded_file else None
    mime_type = uploaded_file.type if uploaded_file else None

    # The backend does all the checking; we only show what happens in plain words.
    with st.spinner("Checking your material, reading the text, running the safety check and indexing it..."):
        try:
            info = api_client.ingest(file_name, file_bytes, mime_type, topic.strip() or None)
        except ApiError as error:
            st.error(error.message)
            return

    st.session_state.session = info
    st.rerun()


def show_ready_summary(info: dict) -> None:
    """Confirmation that the material is valid and ready (user story 1)."""
    st.success(info["message"])
    formatting.show_grounding_label(info["grounding_label"])
    for warning in info["warnings"]:
        st.warning(warning)

    left, middle, right = st.columns(3)
    left.metric("Source", SOURCE_KINDS[info["source_type"]])
    # Word files have no pages, so their text is shown as sections.
    middle.metric("Sections" if info["source_type"] == "docx" else "Pages", info["page_count"])
    right.metric("Searchable chunks", info["chunk_count"])
    st.caption(f"Material: {info['source_name']}")

    # "Start New Topic" (top bar) replaces the old "Use different material" button.
    if st.button("Continue to my study pack →", type="primary"):
        state.go_to("study")
