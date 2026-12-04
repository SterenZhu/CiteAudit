# CiteAudit runtime

The skill bundles its Python modules under scripts/. It uses Python 3.9 or newer, the Python standard library for LaTeX, BibTeX and public metadata requests, and PyMuPDF for text extraction from PDFs. Load the import path from the installed skill directory. Use a Python session or an agent-owned, temporary script to call the functions.

## Inspect and report

~~~python
from pathlib import Path
import sys

skill_dir = Path(r"/absolute/path/to/cite-audit")
sys.path.insert(0, str(skill_dir / "scripts"))

from cite_audit.workflow import inspect_paper, evidence_inputs
from cite_audit.reporter import render_report

review = inspect_paper(
    Path(r"/absolute/path/to/main.tex"),
    online=True,
    fetch_abstract=True,
)
report = render_report(review)
targets = evidence_inputs(review)
~~~

Set online=False for local checks. Set fetch_abstract=True for evidence tasks. A directory, main .tex file, .pdf, or standalone .bib file can be passed to inspect_paper. On Windows use actual absolute paths and read/write UTF-8.

The returned Review contains paper.references, paper.citations, records, and findings. Use a reference's index for automated work and its BibTeX key, sequence number or title when reporting. Each online result contains a status, the accepted metadata when available, the candidate records, query outcomes, field differences, and sourced suggestions. Only bibliographic search terms and identifiers are sent by the built-in lookups. Consult [Crossref's REST API](https://www.crossref.org/documentation/retrieve-metadata/rest-api) and [Semantic Scholar's Graph API](https://api.semanticscholar.org/api-docs/graphs) when interpreting coverage gaps.

For citation evidence, targets carries the exact occurrence and reference index, the local context, the available abstract with provenance, and a full-text URL when supplied by the metadata source. The agent interprets this evidence. In a persistent Python session pass EvidenceAssessment objects to render_report(review, assessments); otherwise add the evidence rows to the rendered audit following [the evidence reference](evidence.md). Keep the source values and uncertainty intact when translating report labels.

## Preview and write repairs

Repairs address the physical entry indices shown by inspect_paper. updates maps entry indices to fields and approved values, keys maps indices to new keys, merges maps removed indices to surviving indices, and normalize applies field ordering, indentation, DOI and page-range normalization. Select only the requested operations.

~~~python
from cite_audit.repair import RepairPlan, preview_repairs, write_revised_copies

plan = RepairPlan(
    updates={7: {"volume": "12"}},
    keys={7: "Wang2024"},
    merges={9: 7},
    normalize=True,
)
preview = preview_repairs(review.paper, plan)
# Review preview.changes, preview.key_mapping and preview.files with the user.
# After approval:
write_revised_copies(preview, Path(r"/absolute/path/to/new-output-directory"))
~~~

The values above are illustrative. Base corrections on the verified record and review both entries when merging. The preview retains existing values when entries disagree unless the user chooses a replacement, fills missing fields from the removed entry, and updates citation links and supported BibTeX key links. CiteAudit checks for resulting key collisions, ambiguous old keys and unresolved keys captured by a rename.

The output directory contains changed copies at their original relative paths. To verify an entire project, overlay those copies on a temporary snapshot and inspect its main file locally. Confirm that the new keys resolve, intended merges removed only the chosen entries, and unchanged unresolved citations remain listed. If the manuscript uses custom citation macros, review their key arguments before approving any rekey or merge.
