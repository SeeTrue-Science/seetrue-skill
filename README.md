# SeeTrue Skill

[![中关村学院 GitHub 组织](https://img.shields.io/badge/Linked%20to-bjzgcai%20Org-blue?logo=github)](https://github.com/bjzgcai)

**Check a research paper against its references, figures, tables and code.** SeeTrue is a skill for coding agents such as Codex and Claude Code. Give it a manuscript and any supporting files you have. It produces a Markdown report with source locations, reproducible checks and a list of what remains unverified.

[中文说明](#中文说明) · [Install](#install) · [Review workflow](SKILL.md) · [SeeTrue website](https://seetrue.science)

## When to use it

- **Before submission**, check that the abstract, tables and appendix tell the same story.
- **During revision**, check updated numbers against the figures and references that depend on them.
- **Before releasing code**, trace a reported result to the data split, configuration and metric in the repository.

Start with a PDF for a manuscript review or a BibTeX file for a bibliography check. Add local code or supplementary tables to extend the review. You can narrow the request to a single claim.

| Review | Evidence | Example question |
| --- | --- | --- |
| Citations | BibTeX or reference list and public records | Does the DOI resolve to the cited paper and version? |
| Manuscript | PDF or LaTeX, including appendices | Does the reported improvement match the baseline in Table 2? |
| Code | Manuscript and local repository | Does the evaluation path override the metric described in the paper? |
| Numbers and figures | PDF, optionally with CSV, TSV or XLSX tables | Can the stated sample size and rounding rule produce the plotted scores? |

## How it works

The main conversation coordinates the review and makes the final decisions. The Python helpers extract evidence, flag patterns and check references to files and lines. The agent reads the sources and evaluates each claim.

```mermaid
flowchart TD
    A["Main conversation · set scope and prepare evidence"]
    A --> C["Citations"]
    A --> P["Manuscript"]
    A --> K["Code"]
    A --> N["Numbers and figures"]
    C --> M["Main conversation · merge candidates and record gaps"]
    P --> M
    K --> M
    N --> M
    M --> R["Rebuttal · sample the source, then challenge each candidate"]
    R --> J["Main conversation · recheck evidence and write the report"]
```

**Why a second pass?** A discrepancy can disappear once you check the definition of a metric. The rebuttal reviewer samples an important claim before seeing the first reviewers’ conclusions, even if they found nothing. The main conversation rechecks high-severity, disputed and newly raised findings against the originals.

When authorized and supported, up to four reviewers work independently in parallel, followed by a fresh rebuttal reviewer. Otherwise the agent performs separate passes in sequence and records that limitation.

## What a finding looks like

*Illustrative example with invented numbers*

> **Table 2, p. 4 · Reported mean**<br>
> The table shows 80% and 90% for two subsets and reports 88% overall. The unweighted mean is 85%. The appendix gives subset sizes of 20 and 80, so the pooled result is (16 + 72) / 100 = 88%.<br>
> **Decision** — Rule out the arithmetic error. If the subset sizes were unavailable, leave the aggregation method as an open question.

The report in `seetrue_report.md` separates findings, open questions and ruled-out leads. Each track records its coverage and gaps. Confirmed bibliography corrections also produce `fixes.bib`.

## Install

Use Python 3.10+ in a virtual environment. Clone into a new skill directory. For Claude Code, replace `~/.codex/skills/seetrue` with `~/.claude/skills/seetrue` in both commands.

```sh
git clone https://github.com/SeeTrue-Science/seetrue-skill.git ~/.codex/skills/seetrue
cd ~/.codex/skills/seetrue
python -m pip install pymupdf pillow openpyxl
python -B -m unittest discover -s tests -v
```

Start a new session in the directory containing your paper. In Codex, try either request.

> Use $seetrue to check the improvements in Table 2 of manuscript.pdf. Show the calculation for each row and flag any missing assumptions.

> Use $seetrue to review manuscript.pdf against ./repo and ./data. Include source locations and list unchecked material separately.

## Limits and privacy

- Code review is static. The skill instructs the agent to leave submitted code, notebooks and macros unexecuted. A review cannot establish misconduct or certify experimental results.
- Automated screening covers up to 120 images and 2,000 rows per file or sheet. XLSX checks use cached values. Similar images and repeated values are leads for inspection.
- Use only materials you are authorized to share with your agent provider. The workflow prohibits uploading manuscripts for lookups and permits authorized public metadata searches. The helpers need no extra API keys. Host charges and data policies still apply.

## 中文说明

**SeeTrue 是给 Codex、Claude Code 等编程智能体使用的论文核查工具。** 投稿前可以检查全文，返修时可以只核对一张表，公开代码前可以比对论文描述与实际实现。报告会标出原文位置、复算过程和未覆盖的材料。

### 可以查什么

| 核查方向 | 需要的材料 | 典型问题 |
| --- | --- | --- |
| 引文 | BibTeX 或参考文献列表 | DOI 对应的标题、作者和版本是否正确？ |
| 正文 | PDF 或 LaTeX | 摘要里的提升幅度能否从表格中的基线算出？ |
| 代码 | 论文和本地代码仓库 | 评测时生效的配置是否覆盖了论文写明的指标？ |
| 数值与图表 | PDF，可附 CSV、TSV、XLSX | 根据样本量、计分方式和舍入规则，能否得到图中的分数？ |

### 为什么要分初审、反驳和终审

例如，表中两组准确率分别是 80% 和 90%，论文却写总体准确率为 88%。初审算出简单平均值为 85%，提出疑问。复核时查到附录中两组各有 20 和 80 个样本，合计答对 16 + 72 = 88 个。按样本汇总后，原文的 88% 成立。**如果缺少分组样本量，报告会把它列为待确认问题。** 这是虚构示例。

主对话根据材料分工，最多并行启动四名初审者。复核者先独立抽查原文，再逐条寻找反证。即使初审零发现，也会抽查。最后由主对话回看关键证据、复算并出具报告。无法使用独立子任务时，改为串行核查并注明限制。

### 如何使用

按[安装步骤](#install)完成配置，在论文所在目录新开 Codex 对话，输入以下请求。

> 用 $seetrue 核查 manuscript.pdf，结合 ./repo 中的代码和 ./data 中的补充表格。请用中文报告每项发现的原文位置、核验方法和建议，并单列未覆盖项。

查看本次工作目录中的 `seetrue_report.md`。有已确认的引文更正时，另附 `fixes.bib`。只提供 PDF 时跳过代码核查。代码只做静态阅读，图像相似或数字重复需要进一步核实，不能据此判定造假。

## License · 许可证

SeeTrue Skill is released under the [MIT License](LICENSE). Third-party dependencies retain their own licenses.

SeeTrue Skill 采用 [MIT 许可证](LICENSE)。第三方依赖各自遵循其原有许可证。
