"""Assemble a citation audit without re-running the checks."""

from collections import Counter
from dataclasses import dataclass, field
from urllib.parse import quote, urlparse

from .models import Paper


@dataclass
class EvidenceAssessment:
    citation: int
    reference: int
    claim: str
    relevance: str
    verdict: str
    level: str = ""
    locator: str = ""
    source: str = ""
    reason: str = ""


@dataclass
class Finding:
    severity: str
    target: str
    reason: str
    original: str = ""
    observed: str = ""
    source: str = ""
    url: str = ""


@dataclass
class Review:
    paper: Paper
    records: list = field(default_factory=list)
    findings: list = field(default_factory=list)


def reference_label(ref) -> str:
    return f"[{ref.index}] {ref.bib_key or ref.title or 'Reference'}"


def citation_location(cite, index: int) -> str:
    if cite.page:
        return f"{cite.source} p. {cite.page}"
    if cite.source and cite.line:
        return f"{cite.source}, line {cite.line}"
    return cite.source or f"Citation {index}"


def _cell(value) -> str:
    text = " ".join(str(value or "").split())
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("|", r"\|")


def _source(label: str, url: str) -> str:
    if urlparse(url).scheme in {"http", "https"}:
        return f"[{_cell(label or 'Source')}]({quote(url, safe=':/?#[]@!$&*+,;=%')})"
    return _cell(label or url)


def render_report(review: Review, assessments=(), *, repairs=None) -> str:
    paper = review.paper
    refs = {ref.index: ref for ref in paper.references}
    locations = {index: cite for index, cite in enumerate(paper.citations, 1) if not cite.nocite}
    findings = sorted(review.findings, key=lambda item: {"critical": 0, "warning": 1, "info": 2}[item.severity])
    totals = Counter(item.severity for item in findings)

    lines = ["# CiteAudit citation review", ""]
    if paper.title:
        lines.extend([_cell(paper.title), ""])
    lines.extend([
        f"- Input: {paper.source_type}",
        f"- References: {len(refs)}",
        f"- Citation occurrences: {len(locations)}",
        f"- Findings: {totals['critical']} critical, {totals['warning']} to review, {totals['info']} informational",
        "",
    ])

    if review.records:
        statuses = Counter(record.status for record in review.records)
        lines.extend(["## Online verification", ""])
        lines.extend(f"- {name}: {count}" for name, count in sorted(statuses.items()))
        lines.append("")

    if findings:
        lines.extend([
            "## Findings", "",
            "| Priority | Reference or location | Finding | Entry | Observed or suggested | Source |",
            "|---|---|---|---|---|---|",
        ])
        for item in findings:
            lines.append(
                f"| {_cell(item.severity)} | {_cell(item.target)} | {_cell(item.reason)} | "
                f"{_cell(item.original)} | {_cell(item.observed)} | {_source(item.source, item.url)} |"
            )
        lines.append("")

    if assessments:
        lines.extend([
            "## Citation evidence", "",
            "| Location | Reference | Claim | Relevance | Verdict | Evidence | Reason |",
            "|---|---|---|---|---|---|---|",
        ])
        seen = set()
        for item in assessments:
            cite = locations.get(item.citation)
            if not cite or item.reference not in cite.ref_indices or item.reference not in refs:
                raise ValueError(f"Assessment does not identify a resolved citation: {item.citation}, {item.reference}")
            identity = (item.citation, item.reference, item.claim)
            if identity in seen:
                raise ValueError(f"Repeated evidence assessment: {identity}")
            seen.add(identity)
            if item.level not in {"", "metadata", "abstract", "full text"}:
                raise ValueError(f"Invalid evidence level: {item.level}")
            if item.verdict in {"supports", "partially supports", "contradicts"} and (
                item.level not in {"abstract", "full text"} or not item.locator or not item.source
            ):
                raise ValueError("A support verdict requires source text and a locator")
            location = citation_location(cite, item.citation)
            reference = reference_label(refs[item.reference])
            evidence = " · ".join(filter(None, (
                _cell(item.level), _cell(item.locator), _source("Source", item.source) if urlparse(item.source).scheme in {"http", "https"} else _cell(item.source)
            )))
            lines.append(
                f"| {_cell(location)} | {_cell(reference)} | {_cell(item.claim)} | "
                f"{_cell(item.relevance)} | {_cell(item.verdict)} | {evidence} | {_cell(item.reason)} |"
            )
        lines.append("")

    if repairs and repairs.files:
        lines.extend(["## Revised copies", ""])
        lines.extend(f"- {_cell(change)}" for change in repairs.changes)
        lines.extend(f"- Modified copy: {_cell(name)}" for name in repairs.files)
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"
