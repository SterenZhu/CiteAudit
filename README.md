# CiteAudit

[中文](README.zh.md)

CiteAudit is an agent skill for academic citation verification and evidence review. It accepts LaTeX projects, PDFs, and BibTeX files. It checks DOI identity and bibliographic fields, finds unresolved citations and duplicate references, and examines whether abstracts or full texts support specific claims. It produces a Markdown report and can prepare revised BibTeX and LaTeX copies after you approve the changes.

Copy the [cite-audit skill directory](skills/cite-audit) into your agent's skills directory. Then ask, for example, “Use CiteAudit to verify the DOIs and check the evidence for the claims in this paper.” The bundled helpers use Python 3.9+ and PyMuPDF for PDF text extraction.

[Skill instructions](skills/cite-audit/SKILL.md) · [Example report](examples/example_report.md) · [MIT license](LICENSE)

## Acknowledgments

- [CiteCheck](https://github.com/color4-alt/CiteCheck) provided the original codebase for paper citation checks.
- [nature-ref-verifier](https://github.com/Yuan1z0825/nature-skills/tree/main/skills/nature-ref-verifier) informed the DOI-first and field-by-field metadata verification workflow.
- [citation-management](https://github.com/K-Dense-AI/scientific-agent-skills/tree/main/skills/citation-management) informed BibTeX parsing, duplicate checks, and citation-key management.

CiteAudit is maintained by [SterenZhu](https://github.com/SterenZhu).
