"""Shared data for extraction, verification, and repair."""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


@dataclass
class Reference:
    index: int
    bib_key: Optional[str] = None
    raw_text: str = ""
    entry_type: Optional[str] = None
    title: str = ""
    authors: str = ""
    year: Optional[str] = None
    venue: str = ""
    doi: Optional[str] = None
    volume: Optional[str] = None
    number: Optional[str] = None
    pages: Optional[str] = None
    url: Optional[str] = None
    issues: List[str] = field(default_factory=list)
    article_number: Optional[str] = None
    source: str = ""
    span: Tuple[int, int] = (0, 0)
    fields: Dict[str, str] = field(default_factory=dict)
    expressions: Dict[str, str] = field(default_factory=dict)


@dataclass
class Citation:
    ref_indices: List[int]
    context_before: str = ""
    context_after: str = ""
    raw_marker: str = ""
    bib_keys: List[str] = field(default_factory=list)
    source: str = ""
    line: int = 0
    key_span: Tuple[int, int] = (0, 0)
    nocite: bool = False
    page: int = 0


@dataclass
class Paper:
    title: str = ""
    abstract: str = ""
    keywords: str = ""
    references: List[Reference] = field(default_factory=list)
    citations: List[Citation] = field(default_factory=list)
    body_text: str = ""
    source_type: str = ""
    sources: Dict[str, str] = field(default_factory=dict)
    bibliography: List[str] = field(default_factory=list)
    issues: List[str] = field(default_factory=list)
