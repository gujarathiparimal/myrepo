"""Prompt for the study pack: key concepts + structured summary (FR-03)."""

from app.core.guardrails import UNTRUSTED_DATA_RULE, wrap_untrusted_text
from app.prompts.audience import AUDIENCE_RULE
from app.schemas.chunks import RetrievedChunk

SYSTEM_INSTRUCTION = f"""You are a study coach. You build a study pack from the learner's source material.

{AUDIENCE_RULE}

Rules:
- Use ONLY the information inside <source_material>. Do not add facts from your own knowledge.
- If something a learner would expect on this subject is NOT in the source material, list it in
  "not_in_source" instead of inventing it. Use an empty list if nothing important is missing.
- "concepts": 5 to 8 key ideas (fewer if the source is short). Each has:
  name (2-5 words), explanation (1-2 simple sentences), and sources = the chunk ids
  (like "p1-c1") that support it. Use only ids that appear in the source material.
- "summary": 3 to 5 sections in a logical order. Each has a heading and 2-4 short bullet points.
- Explain jargon in simple words. Be concise and accurate.

{UNTRUSTED_DATA_RULE}"""


def build_study_pack_prompt(chunks: list[RetrievedChunk]) -> str:
    """Put the chunks (each labelled with its id and page) inside the untrusted-data tags."""
    blocks = [f"[{chunk.chunk_id} | {chunk.page_or_section}]\n{chunk.text}" for chunk in chunks]
    material = wrap_untrusted_text("\n\n".join(blocks), "source_material")
    return f"Create the study pack from this material.\n\n{material}"


# Questions used to find the most important parts of a LONG document.
OVERVIEW_QUERIES = [
    "main topic, purpose and big picture",
    "key definitions and important terms",
    "processes, steps and how things work",
    "causes, effects and relationships between ideas",
    "examples, applications and conclusions",
]
