"""Chunking: split documents into small passages the search can match precisely.

Why: an LLM answers best from 3-5 short, relevant passages, not a whole binder.
Each chunk keeps its source file and heading, so answers can cite where they came from.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

# A chunk aims for about this many words. Small enough to be precise,
# big enough to keep a full instruction together.
TARGET_WORDS = 180


@dataclass(frozen=True)
class Chunk:
    id: str          # stable id, e.g. "sterilization-protocol#2"
    source: str      # file name, e.g. "sterilization-protocol.md"
    title: str       # the document's title (first "# " heading)
    heading: str     # the section heading this chunk sits under
    text: str        # the passage itself


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def chunk_markdown(markdown: str, source: str, target_words: int = TARGET_WORDS) -> list[Chunk]:
    """Split one Markdown document into chunks, one or more per "## " section."""
    lines = markdown.splitlines()
    title = next((ln[2:].strip() for ln in lines if ln.startswith("# ")), Path(source).stem)

    # 1. Group lines into (heading, body) sections.
    sections: list[tuple[str, list[str]]] = []
    heading = title
    body: list[str] = []
    for line in lines:
        if line.startswith("# "):
            continue
        if line.startswith("## "):
            if any(b.strip() for b in body):
                sections.append((heading, body))
            heading, body = line[3:].strip(), []
        else:
            body.append(line)
    if any(b.strip() for b in body):
        sections.append((heading, body))

    # 2. Inside each section, pack paragraphs until the chunk reaches target_words.
    chunks: list[Chunk] = []
    base = _slug(Path(source).stem)
    for heading, body_lines in sections:
        paragraphs = [p.strip() for p in "\n".join(body_lines).split("\n\n") if p.strip()]
        current: list[str] = []
        words = 0
        for para in paragraphs:
            n = len(para.split())
            if current and words + n > target_words:
                chunks.append(_make(base, source, title, heading, current, len(chunks)))
                current, words = [], 0
            current.append(para)
            words += n
        if current:
            chunks.append(_make(base, source, title, heading, current, len(chunks)))
    return chunks


def _make(base: str, source: str, title: str, heading: str, paras: list[str], n: int) -> Chunk:
    return Chunk(id=f"{base}#{n}", source=source, title=title, heading=heading, text="\n\n".join(paras))


def load_chunks(folder: Path) -> list[Chunk]:
    """Chunk every .md file in a folder (sorted, so ids are stable between runs)."""
    chunks: list[Chunk] = []
    for path in sorted(Path(folder).glob("*.md")):
        chunks.extend(chunk_markdown(path.read_text(encoding="utf-8"), path.name))
    return chunks
