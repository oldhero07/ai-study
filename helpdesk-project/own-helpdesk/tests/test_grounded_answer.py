from helpdesk.rag.answer import EvidenceSelection, answer_from_hits
from helpdesk.rag.retriever import RetrievalHit

HIT = RetrievalHit(
    "leave#annual-leave", "leave", "Annual leave",
    "Full-time employees receive 20 annual leave days per calendar year.", 0.74
)


def test_valid_citation_renders_source_text():
    result = answer_from_hits("How many leaves?", [HIT], lambda *_:
        EvidenceSelection(answerable=True, chunk_ids=[HIT.chunk_id]))
    assert result.status == "answered"
    assert result.sources == (HIT.chunk_id,)
    assert HIT.content in result.answer


def test_unsupported_question_abstains():
    result = answer_from_hits("Can I bring pets?", [HIT], lambda *_:
        EvidenceSelection(answerable=False, chunk_ids=[]))
    assert result.status == "unsupported"
    assert not result.sources


def test_fabricated_source_rejected():
    result = answer_from_hits("What is the policy?", [HIT], lambda *_:
        EvidenceSelection(answerable=True, chunk_ids=["fake#policy"]))
    assert result.status == "invalid_evidence"
    assert not result.sources


def test_answer_without_sources_rejected():
    result = answer_from_hits("Policy?", [HIT], lambda *_:
        EvidenceSelection(answerable=True, chunk_ids=[]))
    assert result.status == "invalid_evidence"


def test_no_hits_skips_model():
    def should_not_run(*_):
        raise AssertionError("Model shouldn't run without evidence")
    assert answer_from_hits("Policy?", [], should_not_run).status == "unsupported"
