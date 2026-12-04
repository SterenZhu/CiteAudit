"""Extract manuscript citations and bibliography entries into one shared model."""

import re
from pathlib import Path

from .bibtex_parser import BibTeXParser
from .models import Citation, Paper, Reference


_INCLUDE = re.compile(r"\\(?:input|include|subfile)\s*\{([^{}]+)\}")
_BIBLIOGRAPHY = re.compile(
    r"\\(bibliography|addbibresource)\s*(?:\[[^\]]*\]\s*)?\{([^{}]+)\}"
)
_CITE = re.compile(
    r"(?<!\\)\\(?P<cmd>cite(?:p|t|alp|alt|author|year|yearpar|num)?|parencite|textcite|"
    r"autocite|footcite|smartcite|supercite|fullcite|nocite)"
    r"\*?\s*(?:\[[^\]]*\]\s*){0,2}\{(?P<keys>[^{}]+)\}", re.IGNORECASE
)
_MULTI_CITE = re.compile(
    r"(?<!\\)\\(?:cites|parencites|textcites|autocites|footcites|smartcites|supercites)\*?"
    r"(?P<groups>(?:\s*(?:\[[^\]]*\]\s*){0,2}\{[^{}]+\})+)", re.IGNORECASE
)
_MULTI_KEY = re.compile(r"(?:\[[^\]]*\]\s*){0,2}\{(?P<keys>[^{}]+)\}")
_IGNORE = re.compile(
    r"\\begin\{(verbatim\*?|lstlisting|minted|comment)\}.*?\\end\{\1\}"
    r"|\\verb\*?([^a-zA-Z\s]).*?\2|(?<!\\)(?:\\\\)*%[^\n]*",
    re.DOTALL,
)


def _visible_latex(text: str) -> str:
    return _IGNORE.sub(lambda match: re.sub(r"[^\n]", " ", match[0]), text)


def _read_text(path: Path) -> str:
    return path.read_bytes().decode("utf-8-sig")


def _citations(text: str, source: str = "") -> list:
    visible = _visible_latex(text)
    markers = [(match, match.span("keys"), match["cmd"].lower() == "nocite")
               for match in _CITE.finditer(visible)]
    for match in _MULTI_CITE.finditer(visible):
        offset = match.start("groups")
        for keys in _MULTI_KEY.finditer(match["groups"]):
            markers.append((match, (offset + keys.start("keys"), offset + keys.end("keys")), False))

    citations = []
    for marker, (start, end), nocite in sorted(markers, key=lambda item: item[1]):
        citations.append(Citation(
            ref_indices=[],
            context_before=visible[max(0, marker.start() - 220):marker.start()].replace("\n", " "),
            context_after=visible[marker.end():marker.end() + 220].replace("\n", " "),
            raw_marker=text[marker.start():marker.end()],
            bib_keys=[key.strip() for key in visible[start:end].split(",") if key.strip()],
            source=source,
            line=text.count("\n", 0, marker.start()) + 1,
            key_span=(start, end),
            nocite=nocite,
        ))
    return citations


class PaperParser:
    def parse(self, path: Path) -> Paper:
        path = Path(path).resolve()
        if path.is_dir():
            return self._parse_latex_dir(path)
        if path.suffix.lower() == ".tex":
            return self._parse_latex_file(path)
        if path.suffix.lower() == ".pdf":
            return self._parse_pdf(path)
        if path.suffix.lower() == ".bib":
            paper = Paper(source_type="bibtex")
            self._read_bibliographies(paper, path.parent, [path])
            return paper
        raise ValueError(f"Unsupported file type: {path.suffix}")

    def _parse_latex_dir(self, directory: Path) -> Paper:
        files = sorted(directory.glob("*.tex"))
        if not files:
            raise FileNotFoundError(f"No .tex file found in {directory}")
        main = next((file for file in files if r"\begin{document}" in _visible_latex(_read_text(file))), files[0])
        return self._parse_latex_file(main)

    def _parse_latex_file(self, path: Path) -> Paper:
        root = path.parent
        paper = Paper(source_type="latex")
        declared = []

        def visit(filename: Path, stack: tuple = ()) -> str:
            filename = filename.resolve()
            if filename in stack:
                paper.issues.append(f"Circular LaTeX input: {filename.name}")
                return ""
            if not filename.is_relative_to(root) or not filename.is_file():
                paper.issues.append(f"Unavailable LaTeX input: {filename}")
                return ""
            name = filename.relative_to(root).as_posix()
            if name in paper.sources:
                return ""
            text = _read_text(filename)
            paper.sources[name] = text
            visible = _visible_latex(text)
            paper.citations.extend(_citations(text, name))
            for match in _BIBLIOGRAPHY.finditer(visible):
                values = match[2].split(",") if match[1] == "bibliography" else [match[2]]
                for value in values:
                    declared.append(self._resolve_file(root, filename.parent, value.strip(), ".bib"))
            parts = []
            last = 0
            for match in _INCLUDE.finditer(visible):
                parts.append(visible[last:match.start()])
                child = self._resolve_file(root, filename.parent, match[1].strip(), ".tex")
                parts.append(visit(child, (*stack, filename)))
                last = match.end()
            parts.append(visible[last:])
            return "\n".join(parts)

        body = visit(path)
        paper.body_text = body
        title = re.search(r"\\title\s*\{([^}]*)\}", body)
        abstract = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", body, re.DOTALL)
        if title:
            paper.title = self._clean_latex(title[1])
        if abstract:
            paper.abstract = self._clean_latex(abstract[1])

        if declared:
            self._read_bibliographies(paper, root, declared)
        else:
            paper.references = self._extract_thebibliography(body)
            if not paper.references:
                candidates = sorted(root.glob("*.bib"))
                if len(candidates) == 1:
                    self._read_bibliographies(paper, root, candidates)
                elif candidates:
                    paper.issues.append("Multiple .bib files found without an explicit bibliography declaration")

        indices = {}
        for ref in paper.references:
            if ref.bib_key:
                indices.setdefault(ref.bib_key, []).append(ref.index)
        for cite in paper.citations:
            if cite.nocite:
                continue
            cite.ref_indices = [
                indices[key][0] for key in cite.bib_keys if len(indices.get(key, [])) == 1
            ]
        return paper

    @staticmethod
    def _resolve_file(root: Path, including_dir: Path, value: str, suffix: str) -> Path:
        name = Path(value)
        if not name.suffix:
            name = name.with_suffix(suffix)
        main_relative = root / name
        return main_relative if main_relative.is_file() else including_dir / name

    @staticmethod
    def _read_bibliographies(paper: Paper, root: Path, paths: list) -> None:
        parser = BibTeXParser()
        for path in dict.fromkeys(path.resolve() for path in paths):
            if not path.is_relative_to(root) or not path.is_file():
                paper.issues.append(f"Unavailable bibliography: {path}")
                continue
            source = path.relative_to(root).as_posix()
            text = _read_text(path)
            paper.sources[source] = text
            paper.bibliography.append(source)
            paper.references.extend(parser.parse(text, source, len(paper.references) + 1))
            paper.issues.extend(f"{source}: {issue}" for issue in parser.issues)
            parser.issues.clear()

    def _parse_pdf(self, path: Path) -> Paper:
        from .pdf_parser import PDFParser

        return PDFParser().parse(path)

    def _extract_latex_citations(self, body: str) -> list:
        return _citations(body)

    def _extract_thebibliography(self, body: str) -> list:
        match = re.search(r"\\begin\{thebibliography\}(.*?)\\end\{thebibliography\}", body, re.DOTALL)
        if not match:
            return []
        from .pdf_parser import PDFParser

        entries = re.findall(r"\\bibitem(?:\[[^\]]*\])?\{([^}]*)\}(.*?)(?=\\bibitem|$)", match[1], re.DOTALL)
        refs = []
        for index, (key, text) in enumerate(entries, 1):
            ref = PDFParser()._parse_reference_text(index, " ".join(text.split()))
            ref.bib_key = key
            refs.append(ref)
        return refs

    @staticmethod
    def _clean_latex(text: str) -> str:
        text = re.sub(r"\\[a-zA-Z]+\*?(?:\[[^\]]*\])?", "", text)
        return " ".join(text.replace("{", "").replace("}", "").split())
