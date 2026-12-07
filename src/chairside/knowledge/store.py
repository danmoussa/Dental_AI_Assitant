"""Knowledge stores: where chunks are searched.

Two interchangeable implementations behind one interface (KnowledgeStore):

- LocalKeywordStore: BM25 keyword ranking in pure Python. Works offline, in tests and in CI.
- AzureSearchStore:  Azure AI Search hybrid query (keyword + vector). Production.

Interview point: "the MCP tool depends on an interface, not a vendor, so I can swap the
search engine without touching the tool or the agent."
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from chairside.config import Settings, get_settings
from chairside.knowledge.chunking import Chunk, load_chunks

_WORD = re.compile(r"[a-z0-9]+")
# Very common words carry no meaning for search.
_STOP = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "do", "does", "for", "from", "how", "i",
    "if", "in", "is", "it", "of", "on", "or", "our", "the", "this", "to", "we", "what", "when",
    "where", "which", "who", "with", "you", "your",
})


def tokenize(text: str) -> list[str]:
    return [w for w in _WORD.findall(text.lower()) if w not in _STOP]


@dataclass(frozen=True)
class SearchHit:
    source: str
    title: str
    heading: str
    text: str
    score: float


class KnowledgeStore(Protocol):
    def search(self, query: str, top: int = 3) -> list[SearchHit]: ...

    def list_documents(self) -> list[str]: ...

    def get_document(self, source: str) -> str | None: ...


class LocalKeywordStore:
    """BM25 ranking: rewards chunks that contain the query's rarer words, often."""

    def __init__(self, folder: Path, k1: float = 1.5, b: float = 0.75) -> None:
        self.folder = Path(folder)
        self.chunks: list[Chunk] = load_chunks(self.folder)
        self.k1, self.b = k1, b
        # Index heading + title + text so a heading match counts too.
        self._docs = [tokenize(f"{c.title} {c.heading} {c.text}") for c in self.chunks]
        self._tf = [Counter(d) for d in self._docs]
        self._avg_len = (sum(len(d) for d in self._docs) / len(self._docs)) if self._docs else 0.0
        df: Counter[str] = Counter()
        for d in self._docs:
            df.update(set(d))
        n = len(self._docs)
        self._idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def search(self, query: str, top: int = 3) -> list[SearchHit]:
        terms = tokenize(query)
        scored: list[tuple[float, int]] = []
        for i, tf in enumerate(self._tf):
            length = len(self._docs[i])
            score = 0.0
            for t in terms:
                f = tf.get(t, 0)
                if not f:
                    continue
                norm = f + self.k1 * (1 - self.b + self.b * length / (self._avg_len or 1))
                score += self._idf.get(t, 0.0) * f * (self.k1 + 1) / norm
            if score > 0:
                scored.append((score, i))
        scored.sort(key=lambda s: (-s[0], s[1]))
        return [
            SearchHit(
                source=self.chunks[i].source,
                title=self.chunks[i].title,
                heading=self.chunks[i].heading,
                text=self.chunks[i].text,
                score=round(s, 3),
            )
            for s, i in scored[:top]
        ]

    def list_documents(self) -> list[str]:
        return sorted(p.name for p in self.folder.glob("*.md"))

    def get_document(self, source: str) -> str | None:
        # Only plain file names from the guidelines folder; never a path.
        if source not in self.list_documents():
            return None
        return (self.folder / source).read_text(encoding="utf-8")


class AzureSearchStore:
    """Azure AI Search, signed in with Entra ID (managed identity in Azure, `az login` locally).

    Requires: pip install -e ".[azure]" and an index filled by `chairside-ingest`.
    """

    def __init__(self, settings: Settings) -> None:
        from azure.identity import DefaultAzureCredential, get_bearer_token_provider
        from azure.search.documents import SearchClient
        from openai import AzureOpenAI

        if not settings.search_endpoint:
            raise ValueError("SEARCH_ENDPOINT is not set")
        credential = DefaultAzureCredential()
        self._search = SearchClient(settings.search_endpoint, settings.search_index, credential)
        self._settings = settings
        self._openai = None
        if settings.openai_endpoint:
            token = get_bearer_token_provider(credential, "https://cognitiveservices.azure.com/.default")
            self._openai = AzureOpenAI(
                azure_endpoint=settings.openai_endpoint,
                azure_ad_token_provider=token,
                api_version=settings.openai_api_version,
            )

    def _embed(self, text: str) -> list[float] | None:
        if self._openai is None:
            return None
        result = self._openai.embeddings.create(model=self._settings.embed_deployment, input=text)
        return result.data[0].embedding

    def search(self, query: str, top: int = 3) -> list[SearchHit]:
        from azure.search.documents.models import VectorizedQuery

        vector = self._embed(query)
        vector_queries = (
            [VectorizedQuery(vector=vector, k_nearest_neighbors=top, fields="contentVector")]
            if vector
            else None
        )
        # Hybrid query: keyword (search_text) + vector together.
        results = self._search.search(
            search_text=query,
            vector_queries=vector_queries,
            top=top,
            select=["source", "title", "heading", "content"],
        )
        return [
            SearchHit(
                source=r["source"],
                title=r.get("title", ""),
                heading=r.get("heading", ""),
                text=r["content"],
                score=round(float(r.get("@search.score", 0.0)), 3),
            )
            for r in results
        ]

    def list_documents(self) -> list[str]:
        results = self._search.search(search_text="*", facets=["source,count:1000"], top=0)
        return sorted(f["value"] for f in (results.get_facets() or {}).get("source", []))

    def get_document(self, source: str) -> str | None:
        results = self._search.search(
            search_text="*", filter=f"source eq '{source.replace(chr(39), '')}'", top=200,
            select=["heading", "content", "id"],
        )
        parts = [f"## {r['heading']}\n\n{r['content']}" for r in sorted(results, key=lambda r: r["id"])]
        return "\n\n".join(parts) or None


def get_store(settings: Settings | None = None) -> KnowledgeStore:
    settings = settings or get_settings()
    if settings.knowledge_backend == "azure":
        return AzureSearchStore(settings)
    return LocalKeywordStore(settings.guidelines_dir)
