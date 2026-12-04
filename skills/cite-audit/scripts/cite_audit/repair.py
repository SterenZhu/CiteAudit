"""Preview approved BibTeX changes and write revised copies to a new directory."""

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory

from .models import Paper
from .verifier import normalize_doi, normalize_pages


_FIELD_ORDER = (
    "author", "editor", "title", "journal", "journaltitle", "booktitle", "year", "date",
    "volume", "number", "pages", "eid", "publisher", "doi", "url",
)
_KEY_FIELDS = {"crossref", "xref", "xdata", "related", "entryset"}
_KEY = re.compile(r"[^\s{},=\\#%~]+")
_FIELD = re.compile(r"[a-zA-Z][\w-]*")


@dataclass
class RepairPlan:
    updates: dict = field(default_factory=dict)
    keys: dict = field(default_factory=dict)
    merges: dict = field(default_factory=dict)
    normalize: bool = False


@dataclass
class RepairPreview:
    files: dict
    key_mapping: dict
    changes: list


def _braced(value: str) -> str:
    depth = 0
    for token in re.finditer(r"\\.|[{}]", value, re.DOTALL):
        if token[0] == "{":
            depth += 1
        elif token[0] == "}":
            depth -= 1
            if depth < 0:
                raise ValueError("A BibTeX update has unbalanced braces")
    if depth or re.search(r"(?<!\\)(?:\\\\)*\\$", value):
        raise ValueError("A BibTeX update has unbalanced braces or a trailing escape")
    return "{" + value + "}"


def _map_keys(value: str, mapping: dict, collapse: bool = False) -> str:
    seen = {}
    parts = []
    for part in value.split(","):
        raw_key = part.strip()
        key = mapping.get(raw_key, raw_key)
        if collapse and key in seen and seen[key] != raw_key:
            continue
        seen[key] = raw_key
        if key != raw_key:
            left = len(part) - len(part.lstrip())
            right = len(part.rstrip())
            part = part[:left] + key + part[right:]
        parts.append(part)
    return ",".join(parts)


def _normalize_fields(fields: dict, values: dict) -> dict:
    fields = dict(fields)
    for name, normalize in (("doi", normalize_doi), ("pages", normalize_pages)):
        if name in fields and re.fullmatch(r'\{[^{}]*\}|"[^"]*"', fields[name], re.DOTALL):
            fields[name] = _braced(normalize(values[name]))
    ordered = {name: fields[name] for name in _FIELD_ORDER if name in fields}
    ordered.update((name, expression) for name, expression in fields.items() if name not in ordered)
    return ordered


def preview_repairs(paper: Paper, plan: RepairPlan) -> RepairPreview:
    """Build a non-mutating edit preview from physical entry indices."""
    if not paper.bibliography:
        raise ValueError("Repair requires BibTeX source files")
    if paper.issues:
        raise ValueError("Resolve source and BibTeX parsing issues before generating revised files")
    refs = {ref.index: ref for ref in paper.references if ref.source in paper.bibliography}
    requested = set(plan.updates) | set(plan.keys) | set(plan.merges) | set(plan.merges.values())
    if requested - refs.keys():
        raise ValueError(f"Unknown BibTeX entry indices: {sorted(requested - refs.keys())}")
    if set(plan.merges.values()) & plan.merges.keys():
        raise ValueError("Choose a surviving target for each merge")
    if (set(plan.keys) | set(plan.updates)) & plan.merges.keys():
        raise ValueError("Apply field and key updates to surviving entries")

    by_old_key = {}
    by_new_key = {}
    final_keys = {}
    for index, ref in refs.items():
        survivor = plan.merges.get(index, index)
        key = plan.keys.get(survivor, refs[survivor].bib_key)
        if key == "*" or not _KEY.fullmatch(key):
            raise ValueError(f"Invalid citation key: {key!r}")
        final_keys[index] = key
        by_old_key.setdefault(ref.bib_key, set()).add(key)
        by_new_key.setdefault(key, set()).add(survivor)
    collisions = sorted(key for key, indices in by_new_key.items() if len(indices) > 1)
    if collisions:
        raise ValueError(f"Duplicate keys remain after repair: {', '.join(collisions)}")

    used_keys = {key for cite in paper.citations for key in cite.bib_keys}
    for ref in refs.values():
        for field_name in _KEY_FIELDS & ref.fields.keys():
            used_keys.update(key.strip() for key in ref.fields[field_name].split(","))
    split = sorted(key for key, targets in by_old_key.items() if len(targets) > 1 and key in used_keys)
    if split:
        raise ValueError(f"Resolve ambiguous uses of duplicate keys before renaming: {', '.join(split)}")
    unresolved = used_keys.difference(by_old_key, {"*"})
    if unresolved & by_new_key.keys():
        names = ", ".join(sorted(unresolved & by_new_key.keys()))
        raise ValueError(f"New keys would capture unresolved references: {names}")
    mapping = {old: next(iter(targets)) for old, targets in by_old_key.items()
               if len(targets) == 1 and old not in targets}

    drafts = {index: dict(ref.expressions) for index, ref in refs.items()}
    values = {index: dict(ref.fields) for index, ref in refs.items()}
    changes = []
    for remove, keep in plan.merges.items():
        for name, expression in drafts[remove].items():
            if not values[keep].get(name):
                value = values[remove][name]
                drafts[keep][name] = expression if refs[keep].source == refs[remove].source else _braced(value)
                values[keep][name] = value
        changes.append(f"Merge [{remove}] {refs[remove].bib_key} into [{keep}] {final_keys[keep]}")

    for index, updates in plan.updates.items():
        for name, value in updates.items():
            name = name.lower()
            if not _FIELD.fullmatch(name):
                raise ValueError(f"Invalid BibTeX field: {name!r}")
            original = values[index].get(name)
            if value == original:
                continue
            if value is None:
                drafts[index].pop(name, None)
                values[index].pop(name, None)
            else:
                drafts[index][name] = _braced(value)
                values[index][name] = value
            changes.append(f"[{index}] {name}: {original or '(empty)'} -> {value or '(empty)'}")

    edits = {}
    for index, ref in refs.items():
        if index in plan.merges:
            edits.setdefault(ref.source, []).append((*ref.span, ""))
            continue
        if final_keys[index] != ref.bib_key:
            changes.append(f"[{index}] Key: {ref.bib_key} -> {final_keys[index]}")
        for name in _KEY_FIELDS & values[index].keys():
            updated = _map_keys(values[index][name], mapping, collapse=True)
            if updated != values[index][name]:
                values[index][name] = updated
                drafts[index][name] = _braced(updated)
        fields = _normalize_fields(drafts[index], values[index]) if plan.normalize else drafts[index]
        if plan.normalize or fields != ref.expressions or final_keys[index] != ref.bib_key:
            newline = "\r\n" if "\r\n" in paper.sources[ref.source] else "\n"
            lines = [f"@{ref.entry_type}{{{final_keys[index]},"]
            lines.extend(f"  {name} = {expression}," for name, expression in fields.items())
            rendered = newline.join([*lines, "}"])
            if rendered != ref.raw_text:
                edits.setdefault(ref.source, []).append((*ref.span, rendered))
    if plan.normalize and edits:
        changes.append("Apply BibTeX field ordering, indentation, DOI and page-range normalization")

    for cite in paper.citations:
        if cite.source and cite.key_span != (0, 0):
            start, end = cite.key_span
            original = paper.sources[cite.source][start:end]
            updated = _map_keys(original, mapping, collapse=True)
            if updated != original:
                edits.setdefault(cite.source, []).append((start, end, updated))
    files = {}
    for source, updates in edits.items():
        text = paper.sources[source]
        for start, end, replacement in sorted(updates, reverse=True):
            text = text[:start] + replacement + text[end:]
        if text != paper.sources[source]:
            files[source] = text
    return RepairPreview(files=files, key_mapping=mapping, changes=changes)


def write_revised_copies(preview: RepairPreview, directory: Path) -> None:
    """Write only changed files, under the same relative paths, without overwriting."""
    directory = Path(directory).absolute()
    if not preview.files:
        return
    if not directory.parent.is_dir():
        raise FileNotFoundError(directory.parent)
    if directory.exists():
        raise FileExistsError(directory)
    with TemporaryDirectory(prefix=".cite-audit-", dir=directory.parent) as temporary:
        staged = Path(temporary) / "revised"
        staged.mkdir()
        for relative, text in preview.files.items():
            target = (staged / relative).resolve()
            if not target.is_relative_to(staged.resolve()):
                raise ValueError(f"Invalid output path: {relative}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(text.encode("utf-8"))
        if os.name == "nt":
            staged.rename(directory)
        else:
            directory.mkdir(exist_ok=False)
            try:
                staged.replace(directory)
            except OSError:
                directory.rmdir()
                raise
