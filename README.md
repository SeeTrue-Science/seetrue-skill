# SeeTrue Skill

[![中关村学院 GitHub 组织](https://img.shields.io/badge/Linked%20to-bjzgcai%20Org-blue?logo=github)](https://github.com/bjzgcai)

[SeeTrue](https://seetrue.science) · Manuscript verification for coding agents

The main conversation coordinates up to four parallel reviewers for citations, manuscript consistency, code alignment and numerical or figure checks. An independent reviewer samples original evidence and challenges each candidate. The main conversation verifies the evidence and writes the report. Hosts without delegation use separate serial passes.

## Install

Use Python 3.10+ in a virtual environment. Clone into a new skill directory. For Claude Code use `~/.claude/skills/seetrue`.

```sh
git clone https://github.com/SeeTrue-Science/seetrue-skill.git ~/.codex/skills/seetrue
cd ~/.codex/skills/seetrue
python -m pip install pymupdf pillow openpyxl
python -B -m unittest discover -s tests -v
```

Start a new session and try this request

> Use $seetrue to review manuscript.pdf against ./repo and ./data. List unchecked material separately.

The scripts require no extra API keys. Host usage may incur charges and follows your provider’s data handling policies. Use authorized inputs only. Structural checks cannot certify results or establish misconduct.

## 中文使用说明

按上方命令安装依赖并运行测试。新开对话后可直接输入

> 用 $seetrue 核查论文 PDF、配套代码和补充表格。请给出中文报告、原文位置、复算过程和未覆盖项。

主对话负责分工、合并与终审。引文、正文、代码、数值与图像四条线按材料启用，每条线独立初审。复核者先抽查原文，再逐项寻找反证。零发现也要抽查。仅提供 PDF 时默认不查代码。宿主不支持子任务时改用串行复核并说明限制。

工作目录中的 `seetrue_report.md` 列出核查结果。有确认的引文更正时另附 `fixes.bib`。图像相似和数字重复只作为线索，需结合原文和复算结果判断。详见 [工作流程](SKILL.md)。

## License · 许可证

SeeTrue Skill is released under the [MIT License](LICENSE). Third-party dependencies retain their own licenses.

SeeTrue Skill 采用 [MIT 许可证](LICENSE)。第三方依赖各自遵循其原有许可证。
