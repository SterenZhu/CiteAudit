<div align="center">

# CiteAudit

**学术引用核验与证据审查**

[English](README.md) · [快速开始](#快速开始) · [完整报告示例](examples/example_report.md)

[![Agent Skill](https://img.shields.io/badge/Agent%20Skill-cite--audit-1F6FEB)](skills/cite-audit/SKILL.md)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB)](skills/cite-audit/references/runtime.md)
[![MIT 许可证](https://img.shields.io/badge/License-MIT-2DA44E)](LICENSE)

</div>

CiteAudit 面向 **LaTeX、PDF 和 BibTeX** 的论文引用审查。它能查出 DOI 是否指向正确的论文、书目信息是否与来源一致，也能按需核对被引文献是否支持正文里的具体论断。结果汇总成 Markdown 报告，方便按来源和位置逐条复核。

## 能做什么

| 核查能力 | 具体内容 |
| --- | --- |
| **提取引文与核对引用关系** | 读取 LaTeX 项目、PDF 或独立 BibTeX 文件，找出无法解析的引用键、未引用的文献及重复条目。 |
| **核验 DOI 和书目信息** | 优先按 DOI 查询，必要时用标题和作者匹配。逐项检查标题、作者及顺序、年份、刊会名、卷期、页码和文章号，并标出发表版本间的差异。 |
| **审查正文论断的引用证据** | 结合每次引文出现的上下文，用摘要或可访问的全文判断证据是支持、部分支持、冲突还是不足。报告记录证据来源和可定位的位置。 |
| **预览和修复 BibTeX** | 预览合并重复条目、补全元数据、统一格式或重命名引用键的改动。确认后，在单独的输出目录生成修订版 BibTeX 和受影响的 LaTeX 文件。 |

## 快速开始

1. 请 Agent 安装 [`cite-audit` Skill](skills/cite-audit)，或把整个技能目录复制到 Agent 的技能目录。
2. 附上文件或指定本地项目。在 Codex 里可输入 `$cite-audit` 显式调用。

~~~text
使用 $cite-audit 审查这个 LaTeX 项目，标出指错论文的 DOI、
作者顺序有差异的文献，以及正文中无法解析的引用键。
~~~

| 手头的材料 | 可以这样问 |
| --- | --- |
| **LaTeX 项目** | “检查 `main.tex` 和关联的参考文献库，找出未解析的引用键，并给出有误条目的修复预览。” |
| **论文 PDF** | “核对 Results 中的论断是否有引用证据，能定位时给出来源页码或表格。” |
| **独立 `.bib` 文件** | “找出 `references.bib` 的重复条目和缺失字段。先让我看变更预览，再生成修订版。” |
| **仅做本地检查** | “离线检查这些文件里的引用键和重复条目。” |

内部脚本使用 **Python 3.9+**，联网书目核验使用 Crossref 和 Semantic Scholar。PDF 文本由 PyMuPDF 提取。扫描件请提供可搜索文字的版本。

## 报告长什么样

下面是三种典型发现的示意。报告会保留条目或正文位置，并说明依据。

| 发现 | 报告会提供什么 |
| --- | --- |
| **DOI 指向另一篇论文** | 参考文献条目、稿件中填写的 DOI，以及该 DOI 实际对应的标题。 |
| **正文引用键缺失** | 找不到的引用键和它在正文中的位置。 |
| **摘要无法支撑某个具体数值** | 待核查的论断、证据来源，以及证据为什么不足。可以继续定位全文中的实验或数据表。 |

[查看完整报告示例 →](examples/example_report.md)

## 项目文件

- [`SKILL.md`](skills/cite-audit/SKILL.md) 定义引用核查流程。技能目录内还包含解析脚本与证据审查规则。
- [`AGENTS.md`](AGENTS.md) 记录仓库的开发和测试约定。[`CLAUDE.md`](CLAUDE.md) 与 [`GEMINI.md`](GEMINI.md) 为各自的 Agent 提供项目说明，并指向同一个 Skill。
- [运行参考](skills/cite-audit/references/runtime.md) 介绍内部函数及修复预览。

## 来源与致谢

- [CiteCheck](https://github.com/color4-alt/CiteCheck) 提供了本项目的原始代码基础。
- [nature-ref-verifier](https://github.com/Yuan1z0825/nature-skills/tree/main/skills/nature-ref-verifier) 为 DOI 优先查询和书目信息逐字段核验提供了参考。
- [citation-management](https://github.com/K-Dense-AI/scientific-agent-skills/tree/main/skills/citation-management) 为 BibTeX 解析、重复检查和引用键管理提供了参考。

由 [SterenZhu](https://github.com/SterenZhu) 维护，采用 [MIT 许可证](LICENSE)。
