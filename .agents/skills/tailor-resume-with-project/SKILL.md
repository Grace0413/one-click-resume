---
name: tailor-resume-with-project
description: Tailor a resume to a job description with ATS keyword analysis and evidence-backed edits. Use the bundled Shushu skill to find a practical project when a core job requirement has no supporting experience.
---

# Tailor a resume with an optional project

Run from the One-Click Resume repository root. Read the root README for setup
and use the resume-agent subcommand help for inputs. Ask for the job description
and the user's resume or source documents if missing. Store user inputs and
outputs in an ignored directory such as `work/`, using explicit CLI paths.

1. Run `resume-agent analyze` with the job description, resume, and approved
   facts. Look for existing work that supports core requirements. Use factual
   wording edits for skills or achievements already supported by the evidence.
2. For a material evidence gap, consider existing projects first. If the user
   wants to find a new project, read
   [the bundled Shushu skill](../../../shushu-internship-tool/skills/shushu-internship-tool/SKILL.md)
   and follow its discovery, ranking, and repository review steps. Use the
   user's time and compute constraints. Stop at a recommendation and a plan
   unless the user asks for implementation. The bundled tools run directly from
   the checkout. For example, from the repository root:

   ```sh
   PYTHONPATH="$PWD/shushu-internship-tool/skills/shushu-internship-tool/scripts" \
     python -m shushu_internship_tool.candidate_score --help
   ```

   Apply the same PYTHONPATH to other Shushu module commands.
3. Use `resume-agent propose` with the approved fact database and the master
   resume. Keep proposed projects out of the resume until the user's actual
   contributions and results are documented and approved as facts.
4. After the user reviews the proposal, use `resume-agent approve` and
   `resume-agent render`. Return the validated one-page PDF, its before/after
   diff, and the project recommendation when requested.
