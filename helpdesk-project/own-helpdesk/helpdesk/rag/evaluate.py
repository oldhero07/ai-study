"""Small labelled retrieval diagnostic, not a test of generated answers."""

from dataclasses import dataclass

from helpdesk.rag.ingest import IngestSettings
from helpdesk.rag.retriever import PolicyRetriever


@dataclass(frozen=True)
class Case:
    query: str
    expected: str | None


CASES = [
    Case("How many vacation days do I get each year?", "leave#annual-leave"),
    Case("How early must I apply for a two-week holiday?", "leave#planned-absence"),
    Case("How do I recover a forgotten password?", "it-access#password-recovery"),
    Case("What do I need to connect from home to internal systems?", "it-access#remote-access"),
    Case("How often can I work from home?", "remote-work#remote-days"),
    Case("My keyboard is broken. What should I do?", "it-access#broken-equipment"),
    Case("Are pets allowed in our office?", None),
    Case("What is our company's employee stock option policy?", None),
    Case("Is there a company gym membership benefit?", None),
]


def main() -> None:
    retriever = PolicyRetriever(IngestSettings())
    total_positive = top1 = top3 = 0
    supported_scores: list[float] = []
    unsupported_scores: list[float] = []
    for case in CASES:
        hits = retriever.search(case.query, top_k=3)
        print(f"\nQ: {case.query}")
        print(f"Expected: {case.expected or 'NO DOCUMENT SUPPORT'}")
        for i, hit in enumerate(hits, 1):
            print(f"  {i}. {hit.score:.4f}  {hit.chunk_id}")
        if case.expected is not None:
            total_positive += 1
            ids = [h.chunk_id for h in hits]
            top1 += int(bool(ids) and ids[0] == case.expected)
            top3 += int(case.expected in ids)
            supported_scores.extend(hit.score for hit in hits if hit.chunk_id == case.expected)
        elif hits:
            unsupported_scores.append(hits[0].score)
    print(f"\nSupported queries: top-1 {top1}/{total_positive}, top-3 {top3}/{total_positive}")
    if supported_scores and unsupported_scores:
        print(f"Lowest retrieved relevant score: {min(supported_scores):.4f}")
        print(f"Highest unsupported top score: {max(unsupported_scores):.4f}")
        if min(supported_scores) <= max(unsupported_scores):
            print("Scores overlap: a single similarity threshold cannot separate these examples.")
        else:
            print("These samples separate, but a threshold needs additional held-out queries.")
    print("No answer generation or automatic abstention is being tested yet.")


if __name__ == "__main__":
    main()
