import pytest

from helpdesk.rag.retriever import validate_search


def test_search_strips_whitespace():
    assert validate_search("  VPN access  ", 3) == "VPN access"


@pytest.mark.parametrize("query,top_k", [("", 3), ("   ", 3), ("a" * 4001, 3), ("leave", 0), ("leave", 21)])
def test_bad_search_inputs(query, top_k):
    with pytest.raises(ValueError):
        validate_search(query, top_k)
