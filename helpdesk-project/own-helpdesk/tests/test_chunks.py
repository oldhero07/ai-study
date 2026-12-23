from pathlib import Path

import pytest

from helpdesk.rag.chunks import load_policies, parse_policy

POLICY_DIR = Path(__file__).resolve().parents[1] / "data" / "policies"


def test_current_corpus_has_eight_unique_sections():
    chunks = load_policies(POLICY_DIR)
    assert len(chunks) == 8
    assert len({c.chunk_id for c in chunks}) == 8
    leave = next(c for c in chunks if c.chunk_id == "leave#annual-leave")
    assert "20 annual leave days" in leave.content
    assert leave.section == "Annual leave"
    assert leave.title in leave.embedding_text


def test_chunk_ids_are_deterministic():
    assert load_policies(POLICY_DIR) == load_policies(POLICY_DIR)


def test_empty_section_is_not_silently_indexed(tmp_path):
    doc = tmp_path / "empty.md"
    doc.write_text("# Policy\n\n## Empty\n")
    with pytest.raises(ValueError, match="Empty section"):
        parse_policy(doc)


def test_duplicate_section_ids_are_rejected(tmp_path):
    doc = tmp_path / "duplicate.md"
    doc.write_text("# Policy\n## Same\nOne.\n## Same\nTwo.\n")
    with pytest.raises(ValueError, match="Duplicate section"):
        parse_policy(doc)
