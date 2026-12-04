# CiteAudit

[English](README.md)

CiteAudit 是用于学术引用核验和证据审查的 Agent Skill，支持 LaTeX 项目、PDF 和 BibTeX 文件。它可以核对 DOI 和书目信息，查找未解析引文和重复条目，并依据论文摘要或全文判断引用是否支持正文论断。检查结果汇总在 Markdown 报告中，确认修复方案后可生成修订版 BibTeX 和相关 LaTeX 文件。

将 [cite-audit 技能目录](skills/cite-audit) 复制到 Agent 的技能目录，然后在对话中调用。例如「用 CiteAudit 检查这篇论文的 DOI，并核对正文论断的引用证据」。内部脚本使用 Python 3.9+，PDF 文本提取使用 PyMuPDF。

[Skill 说明](skills/cite-audit/SKILL.md) · [报告示例](examples/example_report.md) · [MIT 许可证](LICENSE)

## 来源与致谢

- [CiteCheck](https://github.com/color4-alt/CiteCheck) 是本项目的代码基础，提供了原有的论文引文检查流程。
- [nature-ref-verifier](https://github.com/Yuan1z0825/nature-skills/tree/main/skills/nature-ref-verifier) 为 DOI 优先查询和书目信息逐字段核验提供了参考。
- [citation-management](https://github.com/K-Dense-AI/scientific-agent-skills/tree/main/skills/citation-management) 为 BibTeX 解析、重复检查和引用键管理提供了参考。

CiteAudit 由 [SterenZhu](https://github.com/SterenZhu) 维护。
