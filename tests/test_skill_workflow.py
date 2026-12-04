from pathlib import Path

import pytest

from cite_audit.repair import RepairPlan, preview_repairs, write_revised_copies
from cite_audit.reporter import render_report
from cite_audit.workflow import evidence_inputs, inspect_paper


def test_latex_skill_audit_and_approved_repairs(tmp_path):
    root = tmp_path / "paper"
    root.mkdir()
    (root / "sec").mkdir()
    (root / "main.tex").write_text(
        r"\begin{document}\input{sec/introduction}\addbibresource{first.bib}"
        r"\bibliography{second}\end{document}", encoding="utf-8",
    )
    (root / "sec" / "introduction.tex").write_text(
        r"\citep[see][p. 2]{first,missing} \parencites{first}[p. 6]{second}" "\n"
        r"% \cite{not-real}" "\n" r"\nocite{second}", encoding="utf-8",
    )
    (root / "first.bib").write_text(
        '@string(venue = "Journal of Systems")\n'
        '@article(first, title={A {Study of {ML}}}, author={Lee, Jane}, year=2024,'
        ' journal=venue, doi={https://doi.org/10.1000/example})\n',
        encoding="utf-8",
    )
    (root / "second.bib").write_text(
        '@article{second, title={A Study of ML}, author={Jane Lee}, year={2024},'
        ' doi={10.1000/example}, pages={1123-30}}\n'
        '@article{unreferenced, title="Other, article", author={Kim, Yu}, year=2025, journal={Journal}}',
        encoding="utf-8",
    )
    (root / "ignored.bib").write_text("@comment{Unrelated bibliography}", encoding="utf-8")

    review = inspect_paper(root / "main.tex", online=False)
    assert len(review.paper.references) == 3
    assert review.paper.references[0].title == "A {Study of {ML}}"
    assert review.paper.references[0].year == "2024"
    assert review.paper.references[0].venue == "Journal of Systems"
    assert review.paper.references[2].title == "Other, article"
    findings = [item for item in review.findings if item.reason == "Unresolved citation key"]
    assert [item.original for item in findings] == ["missing"]
    assert sum("Shared DOI" in item.reason for item in review.findings) == 1
    assert len(evidence_inputs(review)) == 3

    preview = preview_repairs(review.paper, RepairPlan(
        keys={1: "Lee2024"}, merges={2: 1}, updates={1: {"volume": "5"}}, normalize=True,
    ))
    assert preview.key_mapping == {"first": "Lee2024", "second": "Lee2024"}
    assert "pages = {1123--1130}" in preview.files["first.bib"]
    assert "journal = venue" in preview.files["first.bib"]
    assert "@string" in preview.files["first.bib"]
    assert "title = {A {Study of {ML}}}" in preview.files["first.bib"]
    assert r"\citep[see][p. 2]{Lee2024,missing}" in preview.files["sec/introduction.tex"]
    assert r"\parencites{Lee2024}[p. 6]{Lee2024}" in preview.files["sec/introduction.tex"]
    assert r"% \cite{not-real}" in preview.files["sec/introduction.tex"]
    revised = tmp_path / "revised"
    write_revised_copies(preview, revised)
    (revised / "main.tex").write_bytes((root / "main.tex").read_bytes())
    result = inspect_paper(revised / "main.tex", online=False)
    assert [ref.bib_key for ref in result.paper.references] == ["Lee2024", "unreferenced"]
    assert [item.original for item in result.findings if item.reason == "Unresolved citation key"] == ["missing"]
    assert "@article(first" in (root / "first.bib").read_text(encoding="utf-8")
    with pytest.raises(FileExistsError):
        write_revised_copies(preview, revised)


def test_standalone_bib_has_no_manuscript_findings(tmp_path):
    bib = tmp_path / "example.bib"
    bib.write_text('@book{x, title={Paper}, author={Kim, Yu}, year=2024}', encoding="utf-8")
    review = inspect_paper(bib, online=False)
    assert review.paper.source_type == "bibtex"
    assert len(review.paper.references) == 1
    assert not review.findings
    assert "References: 1" in render_report(review)


def test_repair_refuses_to_capture_missing_reference(tmp_path):
    (tmp_path / "main.tex").write_text(r"\cite{missing}", encoding="utf-8")
    (tmp_path / "main.bib").write_text('@book{x, title={Paper}, author={Kim, Yu}, year=2024}', encoding="utf-8")
    paper = inspect_paper(tmp_path, online=False).paper
    with pytest.raises(ValueError, match="capture unresolved"):
        preview_repairs(paper, RepairPlan(keys={1: "missing"}))


def test_real_pdf_preserves_multiple_occurrences_and_page_locations(tmp_path):
    fitz = pytest.importorskip("fitz")
    pdf_path = tmp_path / "paper.pdf"
    with fitz.open() as pdf:
        page = pdf.new_page()
        page.insert_text((72, 72), "The first claim cites prior work [1].")
        page = pdf.new_page()
        page.insert_text((72, 72),
                         "The second claim cites the same paper [1].\nReferences\n"
                         "[1] Jane Wang. Efficient routing. Journal, 2024. doi:10.1000/example")
        pdf.save(pdf_path)

    review = inspect_paper(pdf_path, online=False)
    assert review.paper.references[0].doi == "10.1000/example"
    assert [cite.page for cite in review.paper.citations] == [1, 2]
    assert [target["location"] for target in evidence_inputs(review)] == ["paper.pdf p. 1", "paper.pdf p. 2"]
