"""RAG (Retrieval-Augmented Generation): find the right passage before the AI answers.

Flow: documents -> chunks (chunking.py) -> searchable store (store.py) -> top passages
handed to the LLM with "answer only from these" (see agent/prompts/system.md).
"""

from chairside.knowledge.chunking import Chunk, chunk_markdown, load_chunks
from chairside.knowledge.store import KnowledgeStore, SearchHit, get_store

__all__ = ["Chunk", "KnowledgeStore", "SearchHit", "chunk_markdown", "get_store", "load_chunks"]
