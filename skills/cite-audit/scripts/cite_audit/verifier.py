"""Resolve bibliographic identities and record source-backed metadata differences."""

import json
import re
import unicodedata
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from html import unescape
from typing import Optional
from urllib.error import HTTPError, URLError
from urllib.parse import quote, unquote, urlencode
from urllib.request import Request, urlopen

from .models import Reference


_CROSSREF = "https://api.crossref.org/works"
_SCHOLAR = "https://api.semanticscholar.org/graph/v1/paper"
_SCHOLAR_FIELDS = "title,authors,year,venue,externalIds,abstract,openAccessPdf,journal,publicationTypes,url"
_DOI = re.compile(r"10\.\d{4,9}/\S+", re.IGNORECASE)


def normalize_doi(value: str) -> str:
    value = unquote((value or "").strip())
    value = re.sub(r"^(?:https?://(?:(?:dx\.)?doi\.org)/|doi:\s*)", "", value, flags=re.I)
    return value.strip().casefold()


def normalize_text(value: str) -> str:
    folded = unicodedata.normalize("NFKD", unescape(value or "")).casefold()
    folded = "".join(char for char in folded if not unicodedata.combining(char))
    return " ".join(re.findall(r"[^\W_]+", folded, re.UNICODE))


def normalize_pages(value: str) -> str:
    value = re.sub(r"\s*[‐‑‒–—−-]+\s*", "--", (value or "").strip())
    match = re.fullmatch(r"(\d+)--(\d+)", value)
    if match and len(match[2]) < len(match[1]):
        start, tail = match.groups()
        scale = 10 ** len(tail)
        stop = (int(start) // scale) * scale + int(tail)
        value = f"{start}--{stop if stop >= int(start) else stop + scale}"
    return value


def author_parts(value: str) -> list:
    """Split BibTeX names at unbraced 'and'."""
    parts = []
    depth = 0
    start = 0
    for token in re.finditer(r"\\.|[{}]|\s+and\s+", value, re.IGNORECASE):
        part = token[0]
        if part == "{":
            depth += 1
        elif part == "}" and depth:
            depth -= 1
        elif not depth and part[0].isspace():
            parts.append(value[start:token.start()].strip())
            start = token.end()
    parts.append(value[start:].strip())
    return [part for part in parts if part]


def _name(value: str) -> tuple:
    raw = value.strip()
    if raw.startswith("{") and raw.endswith("}"):
        return normalize_text(raw), ()
    if "," in raw:
        family, given = raw.split(",", 1)
    else:
        given, _, family = raw.rpartition(" ")
    return normalize_text(family), tuple(normalize_text(given).split())


def _same_author(left: str, right: str) -> bool:
    family_l, given_l = _name(left)
    family_r, given_r = _name(right)
    if family_l != family_r:
        return False
    return all(a == b or (a[0] == b[0] and min(len(a), len(b)) == 1)
               for a, b in zip(given_l, given_r))


def _title_similarity(left: str, right: str) -> float:
    left, right = normalize_text(left), normalize_text(right)
    if not left or not right:
        return 0.0
    return SequenceMatcher(None, left, right, autojunk=False).ratio()


@dataclass
class Metadata:
    source: str
    url: str
    title: str = ""
    authors: list = field(default_factory=list)
    years: list = field(default_factory=list)
    venue: str = ""
    doi: str = ""
    volume: str = ""
    number: str = ""
    pages: str = ""
    article_number: str = ""
    abstract: str = ""
    fulltext_url: str = ""
    version: str = ""
    online_year: str = ""
    print_year: str = ""
    related_dois: dict = field(default_factory=dict)


@dataclass
class Difference:
    field: str
    original: str
    observed: str
    severity: str
    reason: str
    source: str
    url: str


@dataclass
class QueryResult:
    ref_index: int
    status: str = "unverifiable"
    metadata: Optional[Metadata] = None
    differences: list = field(default_factory=list)
    suggestions: dict = field(default_factory=dict)
    sources: list = field(default_factory=list)
    attempts: dict = field(default_factory=dict)


def _year(item: dict, field_name: str) -> str:
    parts = ((item.get(field_name) or {}).get("date-parts") or [[]])[0]
    return str(parts[0]) if parts else ""


def _crossref_metadata(item: dict) -> Metadata:
    doi = normalize_doi(item.get("DOI"))
    journal = item.get("journal-issue") or {}
    authors = [
        ", ".join(filter(None, (author.get("family"), author.get("given"))))
        if author.get("family") else "{" + (author.get("name") or author.get("given") or "") + "}"
        for author in item.get("author") or []
    ]
    online_year = _year(item, "published-online")
    print_year = _year(item, "published-print") or _year(journal, "published-print")
    years = list(dict.fromkeys(filter(None, (
        print_year, _year(item, "published"), online_year, _year(item, "issued")
    ))))
    return Metadata(
        source="Crossref",
        url=item.get("URL") or ("https://doi.org/" + doi if doi else _CROSSREF),
        title=(item.get("title") or [""])[0],
        authors=[author for author in authors if author != "{}"],
        years=years,
        venue=(item.get("container-title") or [""])[0],
        doi=doi,
        volume=item.get("volume") or "",
        number=item.get("issue") or journal.get("issue") or "",
        pages=item.get("page") or "",
        article_number=item.get("article-number") or "",
        abstract=unescape(re.sub(r"<[^>]+>", " ", item.get("abstract") or "")).strip(),
        version=item.get("type") or "",
        online_year=online_year,
        print_year=print_year,
        related_dois={
            key: [normalize_doi(related.get("id")) for related in entries
                  if related.get("id-type") == "doi" and related.get("id")]
            for key, entries in (item.get("relation") or {}).items()
            if key in {"is-preprint-of", "has-preprint", "is-version-of", "has-version"}
        },
    )


def _scholar_metadata(item: dict) -> Metadata:
    journal = item.get("journal") or {}
    return Metadata(
        source="Semantic Scholar",
        url=item.get("url") or _SCHOLAR,
        title=item.get("title") or "",
        authors=[author["name"] for author in item.get("authors") or [] if author.get("name")],
        years=[str(item["year"])] if item.get("year") else [],
        venue=(journal.get("name") or item.get("venue") or ""),
        doi=normalize_doi((item.get("externalIds") or {}).get("DOI")),
        volume=journal.get("volume") or "",
        pages=journal.get("pages") or "",
        abstract=item.get("abstract") or "",
        fulltext_url=(item.get("openAccessPdf") or {}).get("url") or "",
        version=", ".join(item.get("publicationTypes") or []),
    )


def _author_match(ref: Reference, record: Metadata) -> bool:
    authors = author_parts(ref.authors)
    return bool(authors and record.authors and _same_author(authors[0], record.authors[0]))


def _same_paper(ref: Reference, record: Metadata, exact_doi: bool = False) -> bool:
    similarity = _title_similarity(ref.title, record.title)
    if exact_doi:
        if not ref.title:
            return _author_match(ref, record) and ref.year in record.years
        return similarity >= 0.9 or (similarity >= 0.72 and _author_match(ref, record))
    if ref.authors and record.authors:
        return similarity >= 0.9 and _author_match(ref, record)
    return bool(similarity == 1 and ref.year and ref.year in record.years)


def _add(result: QueryResult, record: Metadata, field_name: str, original: str, observed: str,
         reason: str, severity: str = "warning") -> None:
    result.differences.append(Difference(
        field_name, original, observed, severity, reason, record.source, record.url
    ))


def _different_version(ref: Reference, record: Metadata) -> bool:
    if not ref.venue:
        return False
    preprint_markers = ("arxiv", "biorxiv", "medrxiv", "ssrn", "preprint")
    preprint_entry = any(marker in normalize_text(ref.venue) for marker in preprint_markers)
    preprint_record = (record.version == "posted-content"
                       or "preprint" in record.version.casefold()
                       or record.doi.startswith("10.48550/arxiv."))
    published_record = (record.version in {"journal-article", "proceedings-article"}
                        or bool(record.venue and (record.volume or record.pages)))
    return ((preprint_record and not preprint_entry and ref.entry_type in {"article", "inproceedings"})
            or (preprint_entry and published_record and not preprint_record))


def _same_observed_field(left: Difference, right: Difference) -> bool:
    if left.field == "author":
        a, b = author_parts(left.observed), author_parts(right.observed)
        return len(a) == len(b) and all(_same_author(x, y) for x, y in zip(a, b))
    return normalize_text(left.observed) == normalize_text(right.observed)


def _compare(ref: Reference, record: Metadata, result: QueryResult) -> None:
    if ref.title and record.title and normalize_text(ref.title) != normalize_text(record.title):
        _add(result, record, "title", ref.title, record.title, "Title differs")
    original = author_parts(ref.authors)
    listed = [author for author in original if normalize_text(author) not in {"others", "et al"}]
    authors = record.authors
    if listed and authors:
        if len(listed) != len(original):
            same = all(_same_author(a, b) for a, b in zip(listed, authors)) and len(listed) <= len(authors)
        else:
            same = len(listed) == len(authors) and all(_same_author(a, b) for a, b in zip(listed, authors))
        if not same:
            same_names = sorted(_name(author)[0] for author in listed) == sorted(_name(author)[0] for author in authors)
            reason = "Author order differs" if same_names else "Author list differs"
            _add(result, record, "author", ref.authors, " and ".join(authors), reason)

    if _different_version(ref, record):
        related = [doi for dois in record.related_dois.values() for doi in dois]
        observed = record.version or record.venue
        if related:
            observed += " / Related DOI: " + ", ".join(related)
        _add(result, record, "version", ref.venue, observed,
             "Entry and source appear to describe different publication versions")
        return

    if ref.year and record.years and ref.year not in record.years:
        _add(result, record, "year", ref.year, " / ".join(record.years), "Publication year differs")
    elif ref.year and record.print_year and ref.year != record.print_year and ref.year == record.online_year:
        _add(result, record, "year", ref.year, record.print_year,
             "Cited year matches online publication; source also lists a print year", "info")

    for field_name, original_value, observed, normalize in (
        ("venue", ref.venue, record.venue, normalize_text),
        ("volume", ref.volume, record.volume, normalize_text),
        ("number", ref.number, record.number, normalize_text),
        ("pages", ref.pages, record.pages, normalize_pages),
        ("article-number", ref.article_number, record.article_number, normalize_text),
    ):
        if original_value and observed and normalize(original_value) != normalize(observed):
            _add(result, record, field_name, original_value, observed, f"{field_name.capitalize()} differs")
    if (not ref.article_number and ref.pages and record.article_number and not record.pages
            and normalize_text(ref.pages) == normalize_text(record.article_number)):
        _add(result, record, "article-number", ref.pages, record.article_number,
             "Entry places the article number in the pages field", "info")


def _suggest(ref: Reference, record: Metadata) -> dict:
    if _different_version(ref, record):
        return {}
    venue_key = "booktitle" if ref.entry_type == "inproceedings" else "journal"
    year = record.print_year or (record.years[0] if len(record.years) == 1 else "")
    return {
        name: value
        for name, original, value in (
            ("title", ref.title, record.title),
            ("author", ref.authors, " and ".join(record.authors)),
            ("year", ref.year, year),
            (venue_key, ref.venue, record.venue),
            ("doi", ref.doi, record.doi),
            ("volume", ref.volume, record.volume),
            ("number", ref.number, record.number),
            ("pages", ref.pages, record.pages),
            ("eid", ref.article_number, record.article_number if not ref.pages else ""),
        )
        if not original and value
    }


def _request(url: str) -> dict:
    request = Request(url, headers={"User-Agent": "CiteAudit-Skill/0.2.0", "Accept": "application/json"})
    with urlopen(request, timeout=10) as response:
        return json.load(response)


class CitationVerifier:
    """Compare the primary record with a second source when identity or fields need review."""

    def __init__(self, transport=None):
        self.transport = transport or _request
        self.cache = {}

    def _get(self, url: str, label: str, result: QueryResult) -> dict:
        if url not in self.cache:
            try:
                data = self.transport(url)
                self.cache[url] = (data, "ok")
            except HTTPError as error:
                if error.code == 404:
                    status = "not indexed"
                elif error.code == 429:
                    status = "rate limited"
                else:
                    status = f"HTTP {error.code}"
                self.cache[url] = ({}, status)
            except (URLError, TimeoutError, OSError, ValueError):
                self.cache[url] = ({}, "temporarily unavailable")
        data, status = self.cache[url]
        result.attempts[label] = status
        return data

    def _search(self, ref: Reference, result: QueryResult) -> list:
        if not ref.title:
            return []
        query = urlencode({"query.bibliographic": " ".join((ref.title, ref.authors)), "rows": 5})
        data = self._get(_CROSSREF + "?" + query, "Crossref title/author", result)
        candidates = [_crossref_metadata(item) for item in (data.get("message") or {}).get("items", [])]
        matches = [record for record in candidates if _same_paper(ref, record)]
        if len(matches) != 1:
            query = urlencode({"query": ref.title, "limit": 5, "fields": _SCHOLAR_FIELDS})
            data = self._get(_SCHOLAR + "/search?" + query, "Semantic Scholar title", result)
            matches.extend(record for record in map(_scholar_metadata, data.get("data") or [])
                           if _same_paper(ref, record))
        by_identifier = {record.doi or record.url: record for record in reversed(matches)}
        return list(by_identifier.values())

    def _lookup_scholar(self, doi: str, result: QueryResult) -> Optional[Metadata]:
        url = _SCHOLAR + "/DOI:" + quote(doi, safe="") + "?" + urlencode({"fields": _SCHOLAR_FIELDS})
        data = self._get(url, "Semantic Scholar DOI", result)
        record = _scholar_metadata(data)
        return record if record.title and record.doi == doi else None

    def verify(self, ref: Reference, *, fetch_abstract: bool = False) -> QueryResult:
        result = QueryResult(ref_index=ref.index)
        doi = normalize_doi(ref.doi)
        direct = None
        secondary = None
        if doi and _DOI.fullmatch(doi):
            url = _CROSSREF + "/" + quote(doi, safe="")
            data = self._get(url, "Crossref DOI", result)
            if isinstance(data.get("message"), dict):
                record = _crossref_metadata(data["message"])
                if record.doi == doi:
                    direct = record
            if not direct or not _same_paper(ref, direct, exact_doi=True):
                secondary = self._lookup_scholar(doi, result)
                if not direct:
                    direct = secondary

        if direct:
            result.sources.append(direct)
        if secondary and secondary is not direct:
            result.sources.append(secondary)

        if doi and not _DOI.fullmatch(doi):
            result.differences.append(Difference(
                "doi", ref.doi, "", "warning", "DOI syntax could not be parsed", "Entry", ""
            ))
        if direct and _same_paper(ref, direct, exact_doi=True):
            result.metadata = direct
        else:
            candidates = self._search(ref, result)
            result.sources.extend(record for record in candidates
                                  if all(record.url != seen.url for seen in result.sources))
            if len(candidates) > 1:
                result.status = "ambiguous"
            if len(candidates) == 1:
                result.metadata = candidates[0]

            if direct:
                different_doi = result.metadata and result.metadata.doi and result.metadata.doi != doi
                different_authors = (ref.authors and direct.authors and not _author_match(ref, direct))
                clear_mismatch = _title_similarity(ref.title, direct.title) < 0.62
                if different_doi or (ref.title and clear_mismatch and different_authors):
                    observed = direct.title
                    if different_doi:
                        observed += f"; matching work DOI: {result.metadata.doi}"
                    _add(result, direct, "doi", ref.doi, observed, "DOI identifies a different work", "critical")
                    result.status = "doi-mismatch"
                else:
                    _add(result, direct, "doi", ref.doi, direct.title, "DOI record and citation identity need review")
                    result.status = "ambiguous"
            elif doi and _DOI.fullmatch(doi):
                note = "DOI could not be verified in available sources"
                if result.metadata and result.metadata.doi and result.metadata.doi != doi:
                    note += "; title/author candidate supplies a different DOI"
                result.differences.append(Difference(
                    "doi", ref.doi, result.metadata.doi if result.metadata else "", "warning",
                    note, result.metadata.source if result.metadata else "", result.metadata.url if result.metadata else ""
                ))

        if result.metadata:
            metadata = result.metadata
            _compare(ref, metadata, result)
            if metadata.doi and metadata.source != "Semantic Scholar" and (
                result.differences or (fetch_abstract and not metadata.abstract)
            ):
                second = self._lookup_scholar(metadata.doi, result)
                if second and _same_paper(ref, second, exact_doi=True):
                    if all(second.url != seen.url for seen in result.sources):
                        result.sources.append(second)

            result.suggestions = _suggest(ref, metadata)
            for record in result.sources:
                if record.doi == metadata.doi and record is not metadata:
                    corroboration = QueryResult(ref_index=ref.index)
                    _compare(ref, record, corroboration)
                    for other in corroboration.differences:
                        if (other.field == "year" and ref.year in metadata.years
                                and all(year in metadata.years for year in record.years)):
                            continue
                        same_field = [issue for issue in result.differences if issue.field == other.field]
                        if not same_field:
                            result.differences.append(other)
                        elif all(not _same_observed_field(issue, other) for issue in same_field):
                            issue = same_field[0]
                            issue.reason += f"; {record.source} reports {other.observed}"
                    conflicting = _suggest(ref, record)
                    for name, value in list(result.suggestions.items()):
                        alternative = conflicting.get(name)
                        if alternative and normalize_text(value) != normalize_text(alternative):
                            del result.suggestions[name]
            if result.status == "unverifiable":
                needs_review = any(issue.severity != "info" for issue in result.differences)
                result.status = "review" if needs_review else "matched"
        return result
