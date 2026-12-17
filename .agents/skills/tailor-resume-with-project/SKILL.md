---
name: tailor-resume-with-project
description: Tailor a one-page resume to a JD and evaluate existing or potential projects when the candidate needs stronger evidence. Includes the repository resume workflow and bundled Shushu project tool.
---

# Resume and project workflow

Start with the [full tailoring workflow](../tailor-resume/SKILL.md). Use the
same candidate setup, analysis, edits, one-page renderer and delivery checks.
Respect requests limited to discussion or project planning.

1. Identify a concrete responsibility the candidate cannot demonstrate yet.
   Consider existing work first, including projects that demonstrate a skill
   through a different domain. A high keyword score alone cannot settle this.
2. For existing, verified work, document the candidate's own contribution,
   tests, scope and results in their approved facts and master. In the profile,
   mark its ID under projects and include it in experience_ids. The renderer
   puts project experience after professional experience. Prefer a plain
   title, a verified repository URL when available and three or four specific
   bullets when supported. Keep the master intact for subsequent applications.
3. For a new project recommendation, use the
   [bundled Shushu workflow](../../../shushu-internship-tool/skills/shushu-internship-tool/SKILL.md).
   Use the candidate's time, hardware and budget. Check repository suitability,
   dependencies and licensing. Save the recommendation in work/jobs/<slug>/project_plan.md
   with the gap, proposed change, interfaces, tests, metrics, how to measure
   them and runnable next steps. Keep plans separate from completed work.
   Stop at a plan unless implementation was requested.

   ```sh
   PYTHONPATH="$PWD/shushu-internship-tool/skills/shushu-internship-tool/scripts" \
     python -m shushu_internship_tool.candidate_score --help
   ```

4. Generate the supported resume now, even if recommendations remain open.
   Do not represent suggested work, upstream results, or agent-authored work
   as the candidate's own achievements. Link the plan separately when created.
