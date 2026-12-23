"""Turn our heading-structured Markdown policies into citation-ready chunks."""

from dataclasses import dataclass
from pathlib import Path
import re


@dataclass(frozen=True)
class PolicyChunk:
    chunk_id: str
    document_id: str
    title: str
    section: str
    content: str

    @property
    def embedding_text(self) -> str:
        # Include metadata so the vector represents the section's context.
        return f"{self.title}\n{self.section}\n{self.content}"


def _slug(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    if not slug:
        raise ValueError("Empty section identifier")
    return slug


def parse_policy(path: Path) -> list[PolicyChunk]:
    """One chunk per level-two heading; suitable for our short policy sections."""
    title = path.stem
    document_id = path.stem
    section: str | None = None
    body: list[str] = []
    chunks: list[PolicyChunk] = []
    seen: set[str] = set()

    def flush() -> None:
        if section is None:
            return
        content = "\n".join(body).strip()
        if not content:
            raise ValueError(f"Empty section: {path.name} / {section}")
        chunk_id = f"{document_id}#{_slug(section)}"
        if chunk_id in seen:
            raise ValueError(f"Duplicate section identifier: {chunk_id}")
        seen.add(chunk_id)
        chunks.append(PolicyChunk(chunk_id, document_id, title, section, content))

    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            title = line[2:].strip()
        elif line.startswith("## "):
            flush()
            section = line[3:].strip()
            body = []
        elif section is not None:
            body.append(line)
    flush()
    if not chunks:
        raise ValueError(f"No policy sections found: {path.name}")
    return chunks


def load_policies(directory: Path) -> list[PolicyChunk]:
    paths = sorted(directory.glob("*.md"))
    if not paths:
        raise ValueError(f"No Markdown policies found in {directory}")
    return [chunk for path in paths for chunk in parse_policy(path)]
