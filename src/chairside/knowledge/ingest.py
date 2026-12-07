"""Ingest: load office documents into Azure AI Search (the R in RAG).

Steps (the 4 you explain in an interview):
  1. Read every .md file in the guidelines folder.
  2. Chunk it (chunking.py) and keep file name + heading with each chunk.
  3. Embed each chunk with Azure OpenAI (text -> 1536 numbers that capture meaning).
  4. Upload text + vector + metadata to an Azure AI Search index (created if missing).

Try it without Azure:  python -m chairside.knowledge.ingest --dry-run
Real run (after `az login` and setting env vars):  python -m chairside.knowledge.ingest
"""

from __future__ import annotations

import argparse
import json

from chairside.config import get_settings
from chairside.knowledge.chunking import Chunk, load_chunks

EMBED_DIMENSIONS = 1536  # text-embedding-3-small


def _key(chunk: Chunk) -> str:
    # Azure AI Search keys allow letters, digits, "_", "-" and "=" only.
    return chunk.id.replace("#", "-")


def create_index(index_client, name: str) -> None:
    from azure.search.documents.indexes.models import (
        HnswAlgorithmConfiguration,
        SearchableField,
        SearchField,
        SearchFieldDataType,
        SearchIndex,
        SimpleField,
        VectorSearch,
        VectorSearchProfile,
    )

    fields = [
        SimpleField(name="id", type=SearchFieldDataType.String, key=True),
        SimpleField(name="source", type=SearchFieldDataType.String, filterable=True, facetable=True),
        SearchableField(name="title", type=SearchFieldDataType.String),
        SearchableField(name="heading", type=SearchFieldDataType.String),
        SearchableField(name="content", type=SearchFieldDataType.String),
        SearchField(
            name="contentVector",
            type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
            searchable=True,
            vector_search_dimensions=EMBED_DIMENSIONS,
            vector_search_profile_name="default",
        ),
    ]
    vector_search = VectorSearch(
        algorithms=[HnswAlgorithmConfiguration(name="hnsw")],
        profiles=[VectorSearchProfile(name="default", algorithm_configuration_name="hnsw")],
    )
    index_client.create_or_update_index(SearchIndex(name=name, fields=fields, vector_search=vector_search))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Load office guidelines into Azure AI Search.")
    parser.add_argument("--dry-run", action="store_true", help="Only print the chunks; no Azure calls.")
    args = parser.parse_args(argv)

    settings = get_settings()
    chunks = load_chunks(settings.guidelines_dir)
    print(f"Found {len(chunks)} chunks in {settings.guidelines_dir}")

    if args.dry_run:
        for c in chunks:
            print(json.dumps({"id": _key(c), "source": c.source, "heading": c.heading,
                              "words": len(c.text.split())}))
        return

    from azure.identity import DefaultAzureCredential, get_bearer_token_provider
    from azure.search.documents import SearchClient
    from azure.search.documents.indexes import SearchIndexClient
    from openai import AzureOpenAI

    if not (settings.search_endpoint and settings.openai_endpoint):
        raise SystemExit("Set SEARCH_ENDPOINT and AZURE_OPENAI_ENDPOINT first (see .env.example).")

    credential = DefaultAzureCredential()  # your `az login` locally; managed identity in Azure
    create_index(SearchIndexClient(settings.search_endpoint, credential), settings.search_index)

    openai = AzureOpenAI(
        azure_endpoint=settings.openai_endpoint,
        azure_ad_token_provider=get_bearer_token_provider(
            credential, "https://cognitiveservices.azure.com/.default"
        ),
        api_version=settings.openai_api_version,
    )
    texts = [f"{c.title} - {c.heading}\n{c.text}" for c in chunks]
    vectors = [d.embedding for d in openai.embeddings.create(model=settings.embed_deployment, input=texts).data]

    docs = [
        {"id": _key(c), "source": c.source, "title": c.title, "heading": c.heading,
         "content": c.text, "contentVector": v}
        for c, v in zip(chunks, vectors, strict=True)
    ]
    results = SearchClient(settings.search_endpoint, settings.search_index, credential).upload_documents(docs)
    ok = sum(1 for r in results if r.succeeded)
    print(f"Uploaded {ok}/{len(docs)} chunks to index '{settings.search_index}'")


if __name__ == "__main__":
    main()
