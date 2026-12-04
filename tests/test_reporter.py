import pytest

from cite_audit.reporter import EvidenceAssessment, render_report
from cite_audit.verifier import CitationVerifier
from cite_audit.workflow import evidence_inputs, inspect_paper


def test_evidence_uses_the_verified_abstract_for_each_occurrence(tmp_path):
    (tmp_path / "main.tex").write_text(
        r"Method A improves latency \cite{source}. Claim B needs more evidence \cite{source}.",
        encoding="utf-8",
    )
    (tmp_path / "refs.bib").write_text(
        '@article{source, title={Benchmark Report}, author={Lee, Jane}, year=2024, doi={10.1000/source}}',
        encoding="utf-8",
    )
    verifier = CitationVerifier(lambda _: {"message": {
        "DOI": "10.1000/source", "title": ["Benchmark Report"],
        "author": [{"family": "Lee", "given": "Jane"}],
        "published": {"date-parts": [[2024]]}, "abstract": "Method A reduces measured latency.",
    }})
    review = inspect_paper(tmp_path, verifier=verifier)
    targets = evidence_inputs(review)
    assert len(targets) == 2
    assert targets[0]["citation"] != targets[1]["citation"]
    assert all(target["abstract"] == "Method A reduces measured latency." for target in targets)
    assert "author=" not in targets[0]["abstract"]
    report = render_report(review, [
        EvidenceAssessment(1, 1, "Method A reduces latency", "relevant", "supports", "abstract",
                           "Abstract", targets[0]["abstract_source"]),
        EvidenceAssessment(2, 1, "Claim B", "relevant", "insufficient evidence", "abstract",
                           "Abstract", targets[1]["abstract_source"]),
    ])
    assert "Method A reduces latency" in report
    assert "insufficient evidence" in report

    with pytest.raises(ValueError, match="requires source text"):
        render_report(review, [EvidenceAssessment(1, 1, "Claim", "relevant", "supports")])
