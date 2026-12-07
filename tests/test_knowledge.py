from pathlib import Path

from chairside.knowledge.chunking import chunk_markdown, load_chunks
from chairside.knowledge.store import LocalKeywordStore, tokenize

GUIDELINES = Path(__file__).resolve().parents[1] / "data" / "guidelines"


def test_chunks_keep_source_and_heading():
    md = "# Title\n\n## First\n\nAlpha beta.\n\n## Second\n\nGamma delta."
    chunks = chunk_markdown(md, "doc.md")
    assert [c.heading for c in chunks] == ["First", "Second"]
    assert all(c.source == "doc.md" and c.title == "Title" for c in chunks)
    assert chunks[0].id == "doc#0"


def test_long_sections_are_split():
    para = " ".join(["word"] * 120)
    md = f"# T\n\n## S\n\n{para}\n\n{para}\n\n{para}"
    assert len(chunk_markdown(md, "t.md", target_words=150)) == 3


def test_sample_guidelines_load():
    chunks = load_chunks(GUIDELINES)
    assert len(chunks) > 20
    assert len({c.id for c in chunks}) == len(chunks), "chunk ids must be unique"


def test_tokenize_drops_stop_words():
    assert tokenize("What is the autoclave log?") == ["autoclave", "log"]


def test_search_finds_the_right_protocol():
    store = LocalKeywordStore(GUIDELINES)
    hit = store.search("how do we record the autoclave cycle", top=1)[0]
    assert hit.source == "sterilization-and-instrument-processing.md"


def test_search_returns_nothing_for_unrelated_text():
    assert LocalKeywordStore(GUIDELINES).search("zzqx flarp", top=3) == []


def test_get_document_rejects_paths():
    store = LocalKeywordStore(GUIDELINES)
    assert store.get_document("../pyproject.toml") is None
    assert store.get_document("scheduling-rules.md").startswith("# Scheduling Rules")
