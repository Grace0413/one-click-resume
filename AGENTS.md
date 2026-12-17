# Working in One-Click Resume

When a user supplies a job description for tailoring, follow the repository
[resume workflow](.agents/skills/tailor-resume/SKILL.md). If the user wants
project advice or lacks relevant evidence, read the
[project extension](.agents/skills/tailor-resume-with-project/SKILL.md) too.
Respect requests limited to discussion, scoring or review.

Use this checkout as the root for every command. Prefer its local environment
and these files even if a global skill has the same name. Do not depend on
account memory, another candidate's files or absolute paths. The writing rules
are in prompts/bullet_tailoring.md, policy and layout presets in
data/workflow_settings.yaml and the English PDF design in templates/resume.tex.j2.
Keep candidate information out of tracked files. Use work/ for private inputs
and applications/ for results. Never publish or submit an application.

For changes to rendering or validation, run pytest with XeLaTeX, latexmk
and Ghostscript available. Inspect the example visually. A changed reference PDF
requires a deliberate design review. Do not replace it to silence a test.
