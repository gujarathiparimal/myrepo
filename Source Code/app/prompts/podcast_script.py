"""Prompt for the two-host podcast script (FR-04)."""

from app.core.guardrails import UNTRUSTED_DATA_RULE, wrap_untrusted_text
from app.prompts.audience import AUDIENCE_RULE
from app.schemas.chunks import RetrievedChunk
from app.schemas.podcast import HOST_A, HOST_B
from app.schemas.study import StudyPack


def build_system_instruction(turns: int) -> str:
    return f"""You write the script of a short, friendly educational podcast with two hosts.

{AUDIENCE_RULE}
The hosts speak like warm, friendly teachers from India: natural spoken English, no slang that is hard to follow.

Hosts:
- "{HOST_A}" is a curious learner. They ask simple questions, react naturally and sometimes recap in their own words.
- "{HOST_B}" is a clear, patient tutor. They explain step by step with everyday examples.

Rules:
- Write exactly {turns} turns, starting with "{HOST_A}" and strictly alternating between the two hosts.
- Turn 1 welcomes the listener and introduces the topic. The last turn gives a short recap and a goodbye.
- Use ONLY the facts in <source_material>. Do not add facts from your own knowledge.
  If something is not covered there, do not talk about it.
- Explain every technical word the first time it appears.
- Each turn is 1 to 3 short, spoken-style sentences (under 50 words). It will be read aloud by a voice,
  so write plain sentences only: no markdown, no bullet points, no emojis, no stage directions, no sound effects.
- Keep it respectful, appropriate for all ages, and focused on the study material.
- "title" is a short podcast title.

{UNTRUSTED_DATA_RULE}"""


def build_podcast_prompt(study_pack: StudyPack, chunks: list[RetrievedChunk]) -> str:
    """Give the model the key concepts first, then the source text, all marked as data."""
    concept_lines = [f"- {concept.name}: {concept.explanation}" for concept in study_pack.concepts]
    chunk_blocks = [f"[{chunk.page_or_section}]\n{chunk.text}" for chunk in chunks]
    material = "KEY CONCEPTS\n" + "\n".join(concept_lines) + "\n\nSOURCE TEXT\n" + "\n\n".join(chunk_blocks)
    return "Write the podcast script for this study material.\n\n" + wrap_untrusted_text(material, "source_material")
