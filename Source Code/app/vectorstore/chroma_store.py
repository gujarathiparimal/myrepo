"""Vector database access (Chroma).

A vector database stores each chunk together with its embedding (a list of
numbers describing its meaning). To search, we embed the question and ask the
database for the chunks whose numbers are closest.

Each study session gets its own "collection" (like a table), so material from
different sessions never mixes.
"""

import logging
from pathlib import Path

import chromadb
from chromadb.config import Settings as ChromaSettings

from app.schemas.chunks import Chunk, RetrievedChunk, reading_order
from app.schemas.common import Grounding

logger = logging.getLogger(__name__)


class ChromaVectorStore:
    """Small wrapper around Chroma so the rest of the app never touches Chroma directly."""

    def __init__(self, persist_dir: Path):
        persist_dir.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(
            path=str(persist_dir),
            settings=ChromaSettings(anonymized_telemetry=False),  # do not send usage data
        )

    @staticmethod
    def _collection_name(session_id: str) -> str:
        return f"session_{session_id}"

    def add_chunks(self, session_id: str, chunks: list[Chunk], embeddings: list[list[float]]) -> None:
        """Store chunks with their embeddings and metadata."""
        collection = self._client.get_or_create_collection(
            name=self._collection_name(session_id),
            metadata={"hnsw:space": "cosine"},  # compare vectors by angle (best for text meaning)
        )
        collection.add(
            ids=[chunk.chunk_id for chunk in chunks],
            documents=[chunk.text for chunk in chunks],
            embeddings=embeddings,
            metadatas=[
                {
                    "source_name": chunk.source_name,
                    "page_or_section": chunk.page_or_section,
                    "page_number": chunk.page_number,
                    "chunk_id": chunk.chunk_id,
                    "grounding": chunk.grounding.value,
                }
                for chunk in chunks
            ],
        )
        logger.info("Stored %d chunk(s) in collection for session %s", len(chunks), session_id)

    def search(self, session_id: str, query_embedding: list[float], k: int) -> list[RetrievedChunk]:
        """Return the k chunks closest in meaning to the query embedding."""
        collection = self._client.get_collection(self._collection_name(session_id))
        k = min(k, collection.count())
        if k == 0:
            return []
        result = collection.query(query_embeddings=[query_embedding], n_results=k)
        chunks = []
        for text, metadata, distance in zip(
            result["documents"][0], result["metadatas"][0], result["distances"][0]
        ):
            # Cosine distance is 0 for identical meaning; turn it into a "higher is better" score.
            chunks.append(_to_chunk(text, metadata, score=1 - distance))
        return chunks

    def get_all(self, session_id: str) -> list[RetrievedChunk]:
        """Return every chunk of the session in reading order (page, then position)."""
        collection = self._client.get_collection(self._collection_name(session_id))
        result = collection.get()
        chunks = [_to_chunk(text, metadata) for text, metadata in zip(result["documents"], result["metadatas"])]
        return sorted(chunks, key=reading_order)

    def delete_session(self, session_id: str) -> None:
        """Remove a session's collection (used when re-indexing)."""
        try:
            self._client.delete_collection(self._collection_name(session_id))
        except Exception:  # noqa: BLE001 - Chroma raises different errors when the collection does not exist
            pass


def _to_chunk(text: str, metadata: dict, score: float = 0.0) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=metadata["chunk_id"],
        text=text,
        source_name=metadata["source_name"],
        page_or_section=metadata["page_or_section"],
        page_number=metadata["page_number"],
        grounding=Grounding(metadata["grounding"]),
        score=score,
    )


# One shared database for the running app, created on first use.
_store: ChromaVectorStore | None = None


def get_vector_store() -> ChromaVectorStore:
    """FastAPI dependency: returns the shared vector store."""
    global _store
    if _store is None:
        from app.config import get_settings  # imported here to avoid a circular import at load time

        _store = ChromaVectorStore(get_settings().chroma_dir)
    return _store
