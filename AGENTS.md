@./skills/cite-audit/SKILL.md

# CiteAudit development

Use the Skill directory as the deployable unit. Keep the parsing, verification, repairs and report helpers importable from skills/cite-audit/scripts. The host agent handles abstract and full-text judgments.

Run python -m pytest before committing behavior changes. The tests exercise uninstalled Skill imports, network fixtures, LaTeX, standalone BibTeX, and PDF parsing. Install PyMuPDF to run the real-PDF fixture. If the original sibling latex_paper demonstration is available, also review its main.tex and main.pdf through inspect_paper with online=False. For that demonstration, expect 19 references and 18 distinct citation markers from LaTeX, and 18 references and 18 distinct citation markers from PDF. Occurrence counts can be higher because the evidence review keeps repeated citations in context. Review any difference against the original inputs.
