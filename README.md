# One-Click Resume

A local-first, fact-grounded resume tailoring system. The planned workflow is:

```text
job description -> structured analysis -> ATS matching -> tailoring proposal
-> truthfulness validation -> human approval -> one-page PDF
```

The source of truth is `data/experience_facts.yaml`. Generated wording may only
use claims traceable to approved fact IDs. Draft or unsupported claims must not
be rendered into a final resume.

`data/master_resume.yaml` is the approved baseline presentation. Tailoring is
incremental: approved proposal bullets replace only explicitly named master
bullet IDs. Every untargeted baseline bullet is preserved until an actual PDF
render proves that the document exceeds one page; only then may the lowest-
priority content be removed, and every removal is recorded in the diff.

The JD must never be used to assemble a resume by selecting entries one by one.
Every run starts from the complete master resume, makes the smallest factual
edits needed to expose supported missing keywords, and renders the complete
result. If and only if it exceeds one page, the renderer first removes redundant
wording from one bullet without losing facts or supported keywords, then renders
again. It removes one complete lowest-value bullet only when wording compression
is insufficient. Every shortening or deletion is followed by a fresh render,
and pruning stops immediately when the PDF is one page. In other words, pruning
is proportional to measured overflow, not to JD similarity.

Before any wording edit, the analyzer creates one decision for every extracted
JD keyword: `emphasize_existing`, `add_supported`, `strengthen_supported`,
`keep_as_is`, or `do_not_add`. Only the first three actions can drive an edit.
The analysis records visible resume evidence, supporting fact IDs, and a written
assessment. Alternative requirements such as “one of Java, Python, or C++” are
scored as a group so an unsupported alternative is not mistaken for a required
gap when another option is already satisfied.

## Getting started

Install with Python 3.11 or newer.

```bash
python -m pip install -e '.[dev]'
pytest
```

The public checkout includes the source, keyword taxonomy, and templates. Supply
your own resume, approved facts, master resume and profile before running the
full tailoring workflow. Use `resume-agent --help` and the individual subcommand
help for available input options.

## Tailor a resume and find a project with Codex

Open the cloned repository in Codex and invoke `$tailor-resume-with-project`
with your job description and resume. If skill discovery is unavailable, ask
Codex to follow the [workflow skill](.agents/skills/tailor-resume-with-project/SKILL.md).

The workflow uses Shushu to find and evaluate projects when the resume lacks
evidence for a core requirement. The skill, scripts, and reference files come
with this checkout. Resume tailoring uses the installation and personal inputs
described above.

## Acknowledgments

The bundled [Shushu Internship Tool](https://github.com/LiuMengxuan04/shushu-internship-tool)
provides project discovery and evaluation guidance. Its
[Apache 2.0 license](shushu-internship-tool/LICENSE) is included.
