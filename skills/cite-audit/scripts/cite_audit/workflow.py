"""Skill-facing functions for inspection, online verification, and evidence review."""

from collections import defaultdict
from itertools import combinations

from .parser import PaperParser
from .reporter import Finding, Review, citation_location, reference_label
from .verifier import CitationVerifier, author_parts, normalize_doi, normalize_text


def inspect_paper(path, *, online=True, fetch_abstract=False, verifier=None) -> Review:
    """Extract once and consolidate structural and source-backed findings."""
    paper = PaperParser().parse(path)
    review = Review(paper)
    review.findings.extend(Finding("warning", "Input", issue) for issue in dict.fromkeys(paper.issues))
    keys = _duplicates(review)
    _check_citations(review, keys)
    verifier = (verifier or CitationVerifier()) if online else None
    for ref in paper.references:
        label = reference_label(ref)
        record = verifier.verify(ref, fetch_abstract=fetch_abstract) if verifier else None
        if record:
            review.records.append(record)
            for issue in record.differences:
                review.findings.append(Finding(
                    issue.severity, label, issue.reason, issue.original, issue.observed, issue.source, issue.url
                ))
            if record.status in {"unverifiable", "ambiguous"} and not record.differences:
                reason = "Candidate identity is ambiguous" if record.status == "ambiguous" else "Paper could not be verified"
                attempted = ", ".join(f"{name} ({status})" for name, status in record.attempts.items())
                review.findings.append(Finding("warning", label, reason, observed=attempted))
            for name, value in record.suggestions.items():
                metadata = record.metadata
                review.findings.append(Finding(
                    "info", label, f"Missing {name}; source supplies a value",
                    observed=value, source=metadata.source, url=metadata.url
                ))
        suggestions = record.suggestions if record else {}
        review.findings.extend(
            Finding("warning", label, issue)
            for issue in ref.issues
            if not (issue.startswith("Missing ") and issue[8:] in suggestions)
        )
    return review


def _duplicates(review: Review) -> dict:
    keys = defaultdict(list)
    dois = defaultdict(list)
    works = defaultdict(list)
    for ref in review.paper.references:
        if ref.bib_key:
            keys[ref.bib_key].append(ref)
        doi = normalize_doi(ref.doi)
        if doi:
            dois[doi].append(ref)
        title = normalize_text(ref.title)
        authors = author_parts(ref.authors)
        if title and authors and ref.year:
            # Compare first surnames across both common BibTeX name orders.
            first = authors[0]
            family = first.split(",", 1)[0] if "," in first else first.rsplit(" ", 1)[-1]
            works[(title, normalize_text(family), ref.year)].append(ref)

    groups = {}
    for groups_by_value, reason, severity in (
        (keys, "Duplicate citation key", "critical"),
        (dois, "Shared DOI; check that both entries identify the same work", "warning"),
        (works, "Matching title, first author and year; check for duplicate entries or versions", "warning"),
    ):
        for value, refs in groups_by_value.items():
            if len(refs) < 2:
                continue
            group = tuple(ref.index for ref in refs)
            if reason.startswith("Matching") and all(pair in groups for pair in combinations(group, 2)):
                continue
            if group not in groups:
                label = ", ".join(reference_label(ref) for ref in refs)
                groups[group] = Finding(severity, label, reason, observed=str(value) if groups_by_value is not works else "")
            elif reason.startswith("Shared"):
                groups[group].reason += "; entries also share a DOI"
    review.findings.extend(groups.values())
    return keys


def _check_citations(review: Review, keys: dict) -> None:
    paper = review.paper
    if paper.source_type == "bibtex":
        return
    indices = {ref.index for ref in paper.references}
    cited = set()
    absent = defaultdict(set)
    for index, cite in enumerate(paper.citations, 1):
        location = citation_location(cite, index)
        if not cite.nocite:
            cited.update(indices.intersection(cite.ref_indices))
        if paper.source_type == "latex":
            for key in cite.bib_keys:
                if key != "*" and key not in keys:
                    absent[key].add(location)
                # Ambiguous keys have their own finding and are not reported as uncited.
                if not cite.nocite:
                    cited.update(ref.index for ref in keys.get(key, []))
        else:
            for missing in set(cite.ref_indices).difference(indices):
                absent[f"[{missing}]"].add(location)
            if not cite.ref_indices:
                absent[cite.raw_marker].add(location)
    for missing, locations in absent.items():
        reason = "Unresolved citation key" if paper.source_type == "latex" else "Unresolved PDF citation marker"
        review.findings.append(Finding(
            "warning", ", ".join(sorted(locations)), reason, original=missing
        ))
    if (paper.citations or paper.source_type == "latex") and not paper.issues:
        for ref in paper.references:
            if ref.index not in cited:
                review.findings.append(Finding("info", reference_label(ref), "No citation found in the extracted body"))


def evidence_inputs(review: Review) -> list:
    """Provide per-occurrence context and abstracts tied to accepted work identities."""
    refs = {ref.index: ref for ref in review.paper.references}
    records = {record.ref_index: record for record in review.records}
    evidence = []
    for index, cite in enumerate(review.paper.citations, 1):
        if cite.nocite:
            continue
        for ref_index in cite.ref_indices:
            ref = refs.get(ref_index)
            if not ref:
                continue
            result = records.get(ref_index)
            accepted = result.metadata if result else None
            alternatives = [record for record in result.sources
                            if accepted and accepted.doi and record.doi == accepted.doi] if result else []
            available = [accepted, *alternatives] if accepted else []
            abstract = next((record for record in available if record.abstract), None)
            fulltext = next((record.fulltext_url for record in available if record.fulltext_url), "")
            evidence.append({
                "citation": index,
                "reference": ref_index,
                "location": citation_location(cite, index),
                "context": f"{cite.context_before}{cite.raw_marker}{cite.context_after}",
                "title": accepted.title if accepted else ref.title,
                "venue": accepted.venue if accepted else ref.venue,
                "doi": accepted.doi if accepted else "",
                "record_url": accepted.url if accepted else "",
                "abstract": abstract.abstract if abstract else "",
                "abstract_source": abstract.url if abstract else "",
                "fulltext_url": fulltext,
            })
    return evidence
