---
name: cite-audit
description: Verify academic citations in LaTeX, PDF, or BibTeX. Check DOI identity, bibliographic fields, duplicate and unresolved references, and evidence for cited claims. Use for citation audits and for approved BibTeX cleanup, rekeying, deduplication, or metadata repair.
---

# CiteAudit

Choose the checks that answer the user's request. For an ordinary paper audit, inspect the citation structure and bibliographic accuracy. Assess claim support when requested. For standalone BibTeX, use the structural and bibliographic checks.

## 1. Parse the input

Use the bundled Python functions in [the runtime reference](references/runtime.md). Give the helper the LaTeX main file when known, or the project folder, PDF, or .bib file. Prefer the LaTeX sources when both forms of the same paper are supplied. Correct missing inputs before treating an unresolved key as a manuscript error. In PDF mode, note gaps from extraction and use the displayed page to check uncertain matches.

## 2. Verify the bibliography

Use DOI-first lookup, then title and author matching for unresolved records. Compare each available field against the work identified by the sources. An exact DOI response establishes which work the DOI represents. Compare that identity with the cited work before accepting the record. Check publication versions and compare the final volume, issue, pages or article number against the applicable version.

Review uncertain or conflicting records using publisher or repository records. Treat a source's missing record, missing field or rate limit as a coverage gap. For verified discrepancies, give the original value, corrected value and source. For ambiguous candidates, identify the evidence needed for a decision.

## 3. Review and repair BibTeX

Check duplicate keys, shared DOIs and matching title/author/year groups. Treat preprints and published versions as related records that may both be intentional. Use the confirmed identity before suggesting field values or merging records. Present a preview for merges, key changes, formatting and field updates. After approval, generate revised copies and a change summary. Preserve original files and verify that updated citation links still resolve. Read [the repair reference](references/runtime.md#preview-and-write-repairs) for field and key handling.

## 4. Check citation evidence

Evaluate each citation occurrence in context. Use the accepted paper's abstract for an abstract-level check and authorized full text for an evidence-level check. Use the [evidence reference](references/evidence.md) to determine verdicts and record source locations. A missing abstract or unavailable full text limits the verdict to what the available evidence supports.

## 5. Deliver the audit

Use one Markdown report with the input and check coverage, prioritized findings, field values and sources, and any requested citation evidence. Reuse the structural and bibliographic findings produced by the inspection. Give the user one finding per issue and cite the relevant source or manuscript location. Add approved repair outputs separately.
