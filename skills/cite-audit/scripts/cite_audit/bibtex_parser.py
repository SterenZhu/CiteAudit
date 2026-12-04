"""Collect BibTeX entries, preserving source offsets and value expressions."""

import re
from datetime import date
from typing import Dict, Iterator, Optional, Tuple

from .models import Reference


_HEADER = re.compile(r"@([a-zA-Z]+)\s*([({])")
_FIELD = re.compile(r"([-\w]+)\s*=\s*(.+)", re.DOTALL)
_MONTHS = "January February March April May June July August September October November December"


def _top_level(text: str, delimiter: str) -> Iterator[str]:
    start = 0
    depth = 0
    quoted = False
    escaped = False
    for index, char in enumerate(text):
        if escaped:
            escaped = False
            continue
        if char == "\\":
            escaped = True
        elif char == "{":
            depth += 1
        elif char == "}" and depth:
            depth -= 1
        elif char == '"' and not depth:
            quoted = not quoted
        elif char == delimiter and not depth and not quoted:
            yield text[start:index]
            start = index + 1
    yield text[start:]


def _entry_end(text: str, start: int, opening: str, ignore_quotes: bool = False) -> Optional[int]:
    depth = 0
    quoted = False
    escaped = False
    closing = "}" if opening == "{" else ")"
    for index in range(start, len(text)):
        char = text[index]
        if escaped:
            escaped = False
            continue
        if char == "\\":
            escaped = True
        elif char == '"' and not depth and not ignore_quotes:
            quoted = not quoted
        elif char == closing and not depth and not quoted:
            return index + 1
        elif char == "{":
            depth += 1
        elif char == "}" and depth:
            depth -= 1
    return None


class BibTeXParser:
    """Read physical entries and keep macros and concatenation available for edits."""

    def __init__(self) -> None:
        self.macros = {month[:3].lower(): month for month in _MONTHS.split()}
        self.issues = []

    def parse(self, bib_content: str, source: str = "", start_index: int = 1) -> list:
        refs = []
        for start, end, entry_type, body in self._entries(bib_content):
            if entry_type in {"comment", "preamble"}:
                continue
            if entry_type == "string":
                for field in _top_level(body, ","):
                    match = _FIELD.fullmatch(field.strip())
                    if match:
                        self.macros[match[1].lower()] = self._value(match[2])
                continue

            key, delimiter, fields = body.partition(",")
            key = key.strip()
            if not delimiter or not key or any(char.isspace() for char in key):
                self.issues.append(f"Invalid BibTeX entry header near line {bib_content.count(chr(10), 0, start) + 1}")
                continue
            expressions = self._extract_fields(fields)
            values = {name: self._value(expression) for name, expression in expressions.items()}
            ref = Reference(
                index=start_index + len(refs),
                bib_key=key,
                entry_type=entry_type,
                raw_text=bib_content[start:end],
                title=values.get("title", ""),
                authors=values.get("author", ""),
                year=values.get("year") or (values.get("date", "")[:4] or None),
                venue=values.get("journal") or values.get("journaltitle") or values.get("booktitle", ""),
                doi=values.get("doi"),
                volume=values.get("volume"),
                number=values.get("number") or values.get("issue"),
                pages=values.get("pages"),
                url=values.get("url"),
                article_number=values.get("eid") or values.get("article-number"),
                source=source,
                span=(start, end),
                fields=values,
                expressions=expressions,
            )
            ref.issues = self._check_format_issues(ref)
            refs.append(ref)
        return refs

    def _entries(self, text: str) -> Iterator[Tuple[int, int, str, str]]:
        position = 0
        while header := _HEADER.search(text, position):
            line_start = text.rfind("\n", position, header.start()) + 1
            comment = re.search(r"(?<!\\)%", text[max(line_start, position):header.start()])
            if comment:
                line_end = text.find("\n", header.end())
                position = len(text) if line_end == -1 else line_end + 1
                continue
            kind = header[1].lower()
            end = _entry_end(text, header.end(), header[2], ignore_quotes=kind == "comment")
            if end is None:
                self.issues.append(f"Unclosed BibTeX entry near line {text.count(chr(10), 0, header.start()) + 1}")
                position = header.end()
                continue
            yield header.start(), end, kind, text[header.end():end - 1]
            position = end

    def _extract_fields(self, body: str) -> Dict[str, str]:
        fields = {}
        for field in _top_level(body, ","):
            if not field.strip():
                continue
            match = _FIELD.fullmatch(field.strip())
            if not match:
                self.issues.append(f"Invalid BibTeX field: {field.strip()[:80]}")
                continue
            name = match[1].lower()
            if name in fields:
                self.issues.append(f"Repeated BibTeX field: {name}")
            fields[name] = match[2].strip()
        return fields

    def _value(self, expression: str) -> str:
        parts = []
        for part in _top_level(expression, "#"):
            part = part.strip()
            if len(part) >= 2 and (part[0], part[-1]) in {("{", "}"), ('"', '"')}:
                parts.append(part[1:-1])
            else:
                parts.append(self.macros.get(part.lower(), part))
        return " ".join("".join(parts).split())

    @staticmethod
    def _check_format_issues(ref: Reference) -> list:
        issues = []
        for field_name, value in (("title", ref.title), ("author", ref.authors), ("year", ref.year)):
            if not value:
                issues.append(f"Missing {field_name}")

        if ref.entry_type == "article" and not (ref.venue or ref.volume):
            issues.append("Article missing journal/volume")
        if ref.entry_type == "inproceedings" and not ref.venue:
            issues.append("Inproceedings missing booktitle")

        venue = ref.venue.lower()
        if any(source in venue for source in ("arxiv", "biorxiv", "medrxiv")):
            issues.append(f"Preprint source: {ref.venue}")
        if ref.year:
            if not ref.year.isdecimal():
                issues.append(f"Invalid year: {ref.year}")
            elif not 1900 <= int(ref.year) <= date.today().year + 1:
                issues.append(f"Suspicious year: {ref.year}")
        journals = ("bmc bioinformatics", "bioinformatics", "nature", "scientific data")
        if ref.entry_type == "inproceedings" and any(journal in venue for journal in journals):
            issues.append("Should be @article, not @inproceedings (venue is a journal)")
        return issues
