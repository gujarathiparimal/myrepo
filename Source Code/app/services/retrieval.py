"""Retrieval (the "R" in RAG): find the chunks most relevant to a question.

Every generator (summary, podcast, quiz, grader) calls `retrieve_chunks`
so the LLM answers from the learner's material instead of from memory.
"""

from app.llm.base import LLMClient
from app.schemas.chunks import RetrievedChunk
from app.vectorstore.chroma_store import ChromaVectorStore


def retrieve_chunks(
    session_id: str,
    query: str,
    llm: LLMClient,
    vector_store: ChromaVectorStore,
    k: int,
) -> list[RetrievedChunk]:
    """Embed the query and return the k most similar chunks of this session."""
    query_embedding = llm.embed_texts([query], is_query=True)[0]
    return vector_store.search(session_id, query_embedding, k)
