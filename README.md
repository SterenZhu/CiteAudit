<div align="center">

# CiteAudit

**Audit academic citations and the evidence behind them**

[中文](README.zh.md) · [Quick start](#quick-start) · [Sample report](examples/example_report.md)

[![Agent Skill](https://img.shields.io/badge/Agent%20Skill-cite--audit-1F6FEB)](skills/cite-audit/SKILL.md)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB)](skills/cite-audit/references/runtime.md)
[![MIT License](https://img.shields.io/badge/License-MIT-2DA44E)](LICENSE)

</div>

CiteAudit reviews references in **LaTeX, PDF, and BibTeX**. It checks whether each DOI identifies the intended paper, whether the bibliographic fields agree with the source, and, when requested, whether the cited work supports the specific claim in your manuscript. Findings go into a Markdown report with sources and locations you can review.

## What it checks

| Check | What CiteAudit does |
| --- | --- |
| **Citation extraction and matching** | Reads LaTeX projects, PDFs, or standalone BibTeX files. Finds unresolved citation keys, unused references, and duplicate entries. |
| **DOI and bibliographic accuracy** | Looks up the DOI first, then uses title and author when needed. Compares the title, authors and their order, year, venue, volume, issue, pages, and article number. Flags differences between publication versions. |
| **Evidence for cited claims** | Reviews the citation in context. Uses the abstract or accessible full text to assess whether the source supports, partially supports, or contradicts the claim, or whether the evidence is insufficient. Links to the source and points to the relevant passage when available. |
| **BibTeX repair** | Previews merges, metadata fixes, formatting, or citation-key changes. After approval, writes revised BibTeX and affected LaTeX files to a separate output directory. |

## Quick start

1. Ask your agent to install the [`cite-audit` skill](skills/cite-audit), or copy the entire directory into the skills folder your agent reads.
2. Attach a file or point to a local project. In Codex, call `$cite-audit` to choose the skill explicitly.

~~~text
Use $cite-audit to audit this LaTeX project. Flag incorrect DOIs,
author-order differences, and unresolved citation keys.
~~~

| Input | Example request |
| --- | --- |
| **LaTeX project** | “Check `main.tex` and its bibliography. List unresolved citations and preview fixes for any incorrect entries.” |
| **Paper PDF** | “Review the citations behind the claims in the Results section. Show the source page or table when available.” |
| **Standalone `.bib`** | “Check `references.bib` for duplicates and missing metadata. Show me the proposed changes before writing a revised copy.” |
| **Local-only check** | “Check these files for broken citation keys and duplicate entries without querying online sources.” |

The bundled helpers use **Python 3.9+**. Online metadata checks use Crossref and Semantic Scholar. PDF text extraction uses PyMuPDF. For scanned documents, provide a text-searchable copy.

## Sample findings

The report records both the reference problem and why it matters. Here are three illustrative findings.

| Finding | What you see in the report |
| --- | --- |
| **DOI points to another paper** | The bibliography entry, the DOI in the manuscript, and the title the DOI actually resolves to. |
| **Citation key cannot be resolved** | The missing key and its location in the manuscript. |
| **Abstract cannot establish the quoted number** | The claim, the source used, and the reason the available evidence is insufficient. A full-text table or experiment may supply the missing evidence. |

[View the complete example report →](examples/example_report.md)

## Project files

- [`SKILL.md`](skills/cite-audit/SKILL.md) is the portable workflow for running an audit. The skill directory also contains the bundled helpers and evidence guidance.
- [`AGENTS.md`](AGENTS.md) records repository development and test conventions. [`CLAUDE.md`](CLAUDE.md) and [`GEMINI.md`](GEMINI.md) give their respective agents project guidance and point to the same skill.
- [Runtime reference](skills/cite-audit/references/runtime.md) describes the helper functions and how to preview a repair.

## Acknowledgments

- [CiteCheck](https://github.com/color4-alt/CiteCheck) provided the original codebase.
- [nature-ref-verifier](https://github.com/Yuan1z0825/nature-skills/tree/main/skills/nature-ref-verifier) informed DOI-first verification and field-by-field metadata checks.
- [citation-management](https://github.com/K-Dense-AI/scientific-agent-skills/tree/main/skills/citation-management) informed BibTeX parsing, duplicate checks, and citation-key management.

Maintained by [SterenZhu](https://github.com/SterenZhu) under the [MIT license](LICENSE).
