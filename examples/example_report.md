# CiteAudit citation review

Illustrative report with synthetic references and findings.

- Input: LaTeX
- References: 3
- Citation occurrences: 3

## Findings

| Priority | Reference or location | Finding | Entry | Observed or suggested | Source |
|---|---|---|---|---|---|
| Critical | [1] lee2024 | DOI identifies a different work | Example DOI A | Unrelated example title | DOI record |
| Warning | methods.tex, line 21 | Unresolved citation key | chen2022 | | Manuscript |
| Warning | [2] wang2023 | Author order differs | Wang; Diaz | Diaz; Wang | Publisher record |
| Info | [3] lim2025 | Missing volume; source supplies a value | | 12 | Publisher record |

## Citation evidence

| Location | Reference | Claim | Relevance | Verdict | Evidence | Reason |
|---|---|---|---|---|---|---|
| results.tex, line 42 | [2] wang2023 | The method reduces inference latency by 30%. | Relevant | Insufficient evidence | Abstract | The abstract reports a speedup without giving its size or measurement conditions. |
