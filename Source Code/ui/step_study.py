"""Screen 2: key concepts and summary (left) with the two-host podcast beside them (right)."""

import base64
import html

import streamlit as st

from ui import api_client, formatting
from ui.api_client import ApiError


def render() -> None:
    session_id = st.session_state.session["session_id"]

    if st.session_state.study_pack is None:
        with st.spinner("Finding the key concepts and writing your summary..."):
            try:
                st.session_state.study_pack = api_client.create_study_pack(session_id)
            except ApiError as error:
                st.error(error.message)
                if st.button("Try again"):
                    st.rerun()
                return

    # The source note is above the columns, so "Key concepts" and the podcast heading start at the same height.
    # The quiz shortcut ("I'm ready for the quiz") is in the topic bar above (ui/topic_bar.py).
    formatting.show_grounding_label(st.session_state.study_pack["grounding_label"])
    study_column, podcast_column = st.columns([2, 1], gap="large")
    with study_column:
        show_study_pack(st.session_state.study_pack)
    with podcast_column:
        show_podcast_section(session_id)


def show_study_pack(pack: dict) -> None:
    st.subheader("Key concepts")
    for concept in pack["concepts"]:
        with st.expander(concept["name"], expanded=False):
            st.write(concept["explanation"])

    st.subheader("Summary")
    for section in pack["summary"]:
        st.markdown(f"**{section['heading']}**")
        for bullet in section["bullets"]:
            st.markdown(f"- {bullet}")

    if pack["not_in_source"]:
        st.warning(
            "Not covered by your material (so not included above): "
            + "; ".join(pack["not_in_source"])
        )
    st.caption("Sources used: " + ", ".join(pack["source_pages"]))


def show_audio_player(wav_bytes: bytes) -> None:
    """Play the podcast in the browser without offering a download.

    The audio is placed inside the page itself, and "nodownload" asks the browser to remove its
    own download item from the player. This is a courtesy for the learner's screen, not copy
    protection: audio that is played can always be recorded.
    """
    encoded = base64.b64encode(wav_bytes).decode("ascii")
    st.html(
        f'<audio controls controlsList="nodownload" style="width:100%" '
        f'src="data:audio/wav;base64,{encoded}"></audio>'
    )


def show_podcast_section(session_id: str) -> None:
    # Earlier material that already has a podcast: ask the backend for it. It returns the saved one
    # straight away, so no new AI or speech request is spent. This comes first because the heading
    # below shows the podcast's title.
    if st.session_state.podcast is None and st.session_state.session["podcast_ready"]:
        with st.spinner("Loading your podcast..."):
            try:
                podcast = api_client.create_podcast(session_id)
                st.session_state.podcast_audio = api_client.download_audio(podcast["audio_url"])
                st.session_state.podcast = podcast
            except ApiError as error:
                st.subheader("Listen: two-host podcast")
                st.error(error.message)
                return

    # Before the podcast exists there is no title yet; afterwards the heading is "Listen: <title written by the AI>".
    if st.session_state.podcast is None:
        st.subheader("Listen: two-host podcast")
        st.write("Prefer listening? Two hosts explain the lesson in a short conversation.")
        if st.button("\U0001F3A7 Create the podcast"):
            with st.spinner("Writing the script and recording the voices - this takes about a minute..."):
                try:
                    podcast = api_client.create_podcast(session_id)
                    audio = api_client.download_audio(podcast["audio_url"]) if podcast["audio_available"] else None
                except ApiError as error:
                    st.error(error.message)
                    return
            st.session_state.podcast = podcast
            st.session_state.podcast_audio = audio
            st.rerun()
        return

    podcast = st.session_state.podcast
    # Same heading size as "Key concepts", but the title written by the AI is in normal weight, not bold.
    # The title is text from the AI, so it is escaped before it goes into HTML.
    title = html.escape(podcast["title"])
    st.markdown(f'### Listen: <span style="font-weight: 400">{title}</span>', unsafe_allow_html=True)

    if podcast["audio_available"] and st.session_state.podcast_audio:
        show_audio_player(st.session_state.podcast_audio)
        minutes, seconds = divmod(int(podcast["duration_seconds"] or 0), 60)
        st.caption(f"Voices: {podcast['audio_engine']} · length {minutes}:{seconds:02d}")
    if podcast["audio_message"]:
        st.warning(podcast["audio_message"])

    with st.expander("Read the transcript"):
        for turn in podcast["turns"]:
            st.markdown(f"**{turn['speaker']}:** {turn['text']}")
