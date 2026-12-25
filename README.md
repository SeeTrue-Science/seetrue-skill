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

The main agent is the conversation you started. It assigns up to four review agents based on the available materials, merges their findings and writes the final report after a separate rebuttal agent challenges the evidence.

![The same main agent coordinates up to four parallel agents for citations, manuscript, code and numerical checks, gathers their findings and makes the final decision after rebuttal.](docs/agents.svg)

The Python helpers extract evidence, flag patterns and check references to files and lines. The agents read the sources and evaluate each claim.

## Review stages

1. **Initial review.** Up to four agents independently check the available materials and record evidence and gaps.
2. **Rebuttal.** A fresh agent samples a key claim before reading the initial findings, even if none were reported. It then looks for counterevidence to each finding.
3. **Final review.** The main agent rechecks high-severity, disputed and new findings against the original sources and repeats the relevant calculations.

If independent agents are unavailable or unauthorized, the main agent performs the stages in sequence and notes this limitation.

The report in `seetrue_report.md` separates findings, open questions and ruled-out leads. Each track records its coverage and gaps. Confirmed bibliography corrections also produce `fixes.bib`.

## Install

### Install with a prompt

Paste this into Codex or Claude Code with local file and terminal access.

```text
Install SeeTrue Skill from https://github.com/SeeTrue-Science/seetrue-skill.git for my current assistant.
Use ~/.codex/skills/seetrue for Codex or ~/.claude/skills/seetrue for Claude Code.
If the destination already exists, check it and report its status without overwriting anything.
Otherwise clone the repository there and review SKILL.md and the scripts before running any code.
Create a separate Python 3.10+ virtual environment outside the skill directory.
With that environment's Python, install pymupdf, pillow and openpyxl, then run
python -B -m unittest discover -s tests -v from the skill directory.
Report the install path, Python executable and test results. Explain how to invoke the skill in a new session.
```

### Manual installation

Use Python 3.10+ in a virtual environment. Clone into a new skill directory. For Claude Code, replace `~/.codex/skills/seetrue` with `~/.claude/skills/seetrue` in both commands.

```sh
git clone https://github.com/SeeTrue-Science/seetrue-skill.git ~/.codex/skills/seetrue
cd ~/.codex/skills/seetrue
python -m pip install pymupdf pillow openpyxl
python -B -m unittest discover -s tests -v
```

### Start a review

Start a new session in the directory containing your paper. If you used a virtual environment, tell the agent which Python executable to use. In Codex, try either request.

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

### 核查流程

1. **初审**。主对话根据材料分工，最多四名初审者并行核查，分别记录证据和未覆盖项。
2. **反驳**。复核者先独立抽查原文中的关键结论，再阅读初审结果，逐项寻找反证。即使初审没有发现问题，也会抽查。
3. **终审**。主对话对照原始材料，复核重大问题、争议项和新发现，重做相关计算并出具报告。

无法独立调用子任务时，主对话会依次完成三个阶段，并在报告中注明这一限制。

### 用提示词安装

将下面这段话复制给能访问本机文件和终端的 Codex 或 Claude Code。也可以按[命令行步骤](#manual-installation)手动安装。

```text
请从 https://github.com/SeeTrue-Science/seetrue-skill.git 为当前助手安装 SeeTrue Skill。
Codex 安装到 ~/.codex/skills/seetrue，Claude Code 安装到 ~/.claude/skills/seetrue。
如果目标目录已存在，只检查并告诉我安装状态，不要覆盖文件。
否则将仓库克隆到目标目录，先检查 SKILL.md 和脚本，再运行代码。
请在 Skill 目录外创建独立的 Python 3.10 或更高版本虚拟环境。
用该环境安装 pymupdf、pillow 和 openpyxl，并在 Skill 目录下用该环境的 Python 运行
python -B -m unittest discover -s tests -v
最后告诉我安装路径、Python 解释器路径、测试结果，以及如何在新对话中调用它。
```

### 如何使用

安装后，在论文所在目录新开 Codex 对话。如果使用了虚拟环境，请告诉助手上一步返回的 Python 解释器路径。可以这样发起核查。

> 用 $seetrue 核查 manuscript.pdf，结合 ./repo 中的代码和 ./data 中的补充表格。请用中文报告每项发现的原文位置、核验方法和建议，并单列未覆盖项。

查看本次工作目录中的 `seetrue_report.md`。有已确认的引文更正时，另附 `fixes.bib`。只提供 PDF 时跳过代码核查。代码只做静态阅读，图像相似或数字重复需要进一步核实，不能据此判定造假。

## License · 许可证

SeeTrue Skill is released under the [MIT License](LICENSE). Third-party dependencies retain their own licenses.

SeeTrue Skill 采用 [MIT 许可证](LICENSE)。第三方依赖各自遵循其原有许可证。
