"""Podcast script generation (US-08 / FR-04): a conversation between two hosts."""

import logging
import re

from app.config import Settings
from app.core.errors import LLMError
from app.llm.base import LLMClient
from app.prompts.podcast_script import build_podcast_prompt, build_system_instruction
from app.schemas.podcast import HOST_A, HOST_B, PodcastScriptDraft, PodcastTurn
from app.schemas.session import Session
from app.schemas.study import StudyPack
from app.services.study_pack import select_chunks_for_overview
from app.vectorstore.chroma_store import ChromaVectorStore

logger = logging.getLogger(__name__)

MIN_TURNS = 6  # fewer than this is not really a conversation


def generate_podcast_script(
    session: Session,
    study_pack: StudyPack,
    llm: LLMClient,
    vector_store: ChromaVectorStore,
    settings: Settings,
) -> PodcastScriptDraft:
    """Ask the LLM for the script, then clean and check it. Tries twice before giving up."""
    chunks = select_chunks_for_overview(session, llm, vector_store, settings)
    prompt = build_podcast_prompt(study_pack, chunks)
    system_instruction = build_system_instruction(settings.podcast_turns)

    for attempt in (1, 2):
        # A little creativity is good for conversation, so the temperature is higher than for facts.
        draft = llm.generate_json(prompt, PodcastScriptDraft, system_instruction, temperature=0.7)
        turns = clean_turns(draft.turns, settings.podcast_max_turn_chars)
        if is_usable_script(turns):
            logger.info("Podcast script for session %s: %d turns", session.session_id, len(turns))
            return PodcastScriptDraft(title=draft.title.strip() or "Study podcast", turns=turns)
        logger.warning("Podcast script attempt %d was not usable (%d turns)", attempt, len(turns))

    raise LLMError("Could not write a good podcast script. Please try again.")


def clean_turns(turns: list[PodcastTurn], max_chars: int) -> list[PodcastTurn]:
    """Fix the speaker names, remove symbols a voice would read aloud, shorten very long turns."""
    cleaned = []
    for turn in turns:
        speaker = normalise_speaker(turn.speaker)
        text = clean_spoken_text(turn.text, max_chars)
        if speaker and text:  # drop turns with an unknown speaker or no text
            cleaned.append(PodcastTurn(speaker=speaker, text=text))
    return cleaned


def normalise_speaker(name: str) -> str | None:
    """Map "host a", "Host A:", "A" ... to our two fixed names. Anything else returns None."""
    letter = re.sub(r"[^a-z]", "", name.lower().replace("host", ""))
    return {"a": HOST_A, "b": HOST_B}.get(letter)


def clean_spoken_text(text: str, max_chars: int) -> str:
    """Make text safe to read aloud."""
    text = re.sub(r"\[[^\]]*\]", " ", text)  # [stage directions]
    text = re.sub(r"[*#_`~>|]", "", text)  # markdown symbols a voice would pronounce
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > max_chars:
        # Cut at the last full sentence that fits; if there is none, cut at the limit.
        shortened = text[:max_chars]
        last_stop = max(shortened.rfind(". "), shortened.rfind("? "), shortened.rfind("! "))
        text = shortened[: last_stop + 1] if last_stop > max_chars * 0.4 else shortened
    return text


def is_usable_script(turns: list[PodcastTurn]) -> bool:
    """A script needs enough turns and both hosts must speak."""
    return len(turns) >= MIN_TURNS and {turn.speaker for turn in turns} == {HOST_A, HOST_B}
