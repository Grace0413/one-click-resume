# One-Click Resume

提供原始简历和岗位描述（JD），即可生成一页英文简历、逐条修改说明和岗位关键词报告。仓库自带写作规则、排版模板和两套 Codex Skill，无需配置个人 Memory 或全局 Skill。

## 简历效果预览

下面是为虚构候选人 Robin Chen 定制的后端工程师简历。点击图片可查看完整 PDF。

<p align="center">
  <a href="examples/expected_resume.pdf">
    <img src="examples/expected_resume.png" width="760" alt="Robin Chen 的一页英文简历示例，依次展示教育背景、工作经历、项目经历和技术技能">
  </a>
</p>

[查看岗位描述](examples/backend/jd.txt) · [对照原始简历](examples/candidate/resume.txt) · [打开高清 PDF](examples/expected_resume.pdf)

## 在 Codex 里使用

下载或克隆本仓库，打开仓库根目录，附上原始简历和 JD，发送下面这段话。

> 请按本仓库 AGENTS.md 和 $tailor-resume 工作流，检查并准备本地环境，用我的简历建立个人资料、经历事实库和完整母版。按这份 JD 逐条优化经历和技能，使用仓库默认模板生成并检查一页英文 PDF，给我 PDF、修改对照和关键词分析。遇到无法确认的事实请先问我。

需要项目建议时用 `$tailor-resume-with-project`。如果工具未识别 Skill，请它直接读取[完整工作流](.agents/skills/tailor-resume/SKILL.md)和[项目扩展](.agents/skills/tailor-resume-with-project/SKILL.md)。新项目计划单独交付，已有证据的项目可以放入简历。

首次使用时，Codex 根据你提供的材料建立个人文件。后续在同一目录提供新 JD 即可。每次结果位于 `applications/<岗位名>/`。请检查内容后再投递。项目不会自动发送简历。

## Run the reference example

Use Python 3.11 or newer, XeLaTeX, latexmk and Latin Modern OpenType fonts.
Ghostscript adds a PNG preview and enables visual regression checks. On macOS
use MacTeX and Ghostscript. On Debian or Ubuntu install `texlive-xetex`,
`texlive-latex-extra`, `lmodern`, `latexmk` and `ghostscript`. On Windows
use TeX Live and Ghostscript, then activate the environment with
`.venv\Scripts\Activate.ps1` in PowerShell.

Run from the repository root. These commands use a POSIX shell.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -c constraints.txt -e '.[dev]'
resume-agent draft --candidate examples/candidate --job examples/backend --output-dir work/demo
python -m pytest -q
```

Open `work/demo/Resume.pdf` and compare it with the [reference](examples/expected_resume.pdf).
The example has 14 bullets, two course lists and a linked project. The test
checks text and, with Ghostscript, compares rasterized pages. The reference
was produced with Python 3.12 and TeX Live 2026. Use the same TeX distribution,
fonts, checkout and Python constraints for close reproduction. Other TeX
versions can change line breaks. Tests requiring a TeX installation skip if
the executables are missing.

## Tailor a real application

Read the [candidate setup guide](.agents/skills/tailor-resume/SKILL.md).
Keep personal files in ignored folders. Never put personal data in examples.
Use a fresh job slug for each application.

```text
work/candidate/
  resume.txt                Original visible resume text
  experience_facts.yaml     Approved roles, evidence and metrics
  master_resume.yaml        Complete baseline with stable IDs
  resume_profile.yaml       Contact, education, role order, projects and skills
work/jobs/backend/
  jd.txt                    Job description
  edits.json                Role-specific edits written by Codex or the user
```

```sh
resume-agent analyze --jd work/jobs/backend/jd.txt \
  --resume-text work/candidate/resume.txt --facts work/candidate/experience_facts.yaml \
  --output work/jobs/backend/analysis.json
# Review the report and prepare edits.json following examples/backend/edits.json.
resume-agent draft --candidate work/candidate --job work/jobs/backend
```

The local draft command replays supplied edits without calling a model or
requiring an API key. Codex or a human writes the edits after reviewing the JD.
For an optional API-based proposal, install the llm extra and use
`resume-agent propose --model MODEL` with explicit inputs. That path sends
the JD, baseline bullets, approved skills and supporting facts to the API.
Use `propose --edits FILE`, `approve` and `render` for staged local review.
See each command's `--help` for paths.

The shared [writing prompt](prompts/bullet_tailoring.md) requires individual
keyword decisions, a role review of every bullet, and evidence for new skills.
The [settings](data/workflow_settings.yaml) specify the draft workflow and
layout presets. The renderer tries the complete resume first, then shorter
validated wording and finally the lowest-priority bullet if needed. It stops
as soon as a valid one-page result fits. The [template](templates/resume.tex.j2)
handles optional courses, GPA, contact links and projects.

Review `Resume.pdf`, `diff.md` and `keyword_analysis.md`. The report measures
coverage of the supplied baseline against a local taxonomy. Internal records,
including validation and the preview when available, live under `_internal/`.
The validator checks citations, known terms, numbers, skills and PDF structure.
Human review is still needed for accuracy, attribution and the strength of the
writing. Model outputs can vary. Keep the original inputs and edits.json to
replay a specific version.

## Acknowledgments

The bundled [Shushu Internship Tool](https://github.com/LiuMengxuan04/shushu-internship-tool)
provides project discovery and evaluation guidance. Its
[Apache 2.0 license](shushu-internship-tool/LICENSE) is included.
