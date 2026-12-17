"""Command-line entry point for the staged pipeline."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import tempfile
from dataclasses import asdict
from pathlib import Path

from .approval import create_approval
from .facts import FactDatabase
from .jd import analyze_jd
from .keywords import KeywordTaxonomy
from .llm import LocalEdits, OpenAIResponsesLLM
from .master_resume import load_master_resume
from .matching import analyze_ats
from .models import ATSAnalysis
from .profile import load_profile
from .rendering import build_render_context, render_one_page_pdf
from .resume_text import extract_docx_text
from .settings import load_settings
from .tailoring import generate_proposal

DEFAULT_FACTS = Path("data/experience_facts.yaml")
DEFAULT_TAXONOMY = Path("data/keyword_taxonomy.yaml")
DEFAULT_RESUME = Path("original_resume.docx")
DEFAULT_PROFILE = Path("data/resume_profile.yaml")
DEFAULT_TEMPLATE = Path("templates/resume.tex.j2")
DEFAULT_MASTER = Path("data/master_resume.yaml")


STATUS_LABELS = {
    "present": "已包含",
    "supported_but_missing": "未直接包含，但事实支持",
    "supported_but_weak": "表达较弱，事实支持",
    "unsupported": "未包含且无事实支持",
}
ACTION_LABELS = {
    "emphasize_existing": "强调已有表述",
    "add_supported": "允许最小补充",
    "strengthen_supported": "允许保守加强",
    "keep_as_is": "保持不变",
    "do_not_add": "禁止添加",
}


def _ats_payload(ats: ATSAnalysis) -> dict:
    payload = asdict(ats)
    payload["category_scores"] = [
        {**asdict(score), "percentage": score.percentage}
        for score in ats.category_scores
    ]
    action_counts: dict[str, int] = {}
    for match in ats.matches:
        action_counts[match.action.value] = action_counts.get(match.action.value, 0) + 1
    satisfied_groups = {
        match.keyword.requirement_group
        for match in ats.matches
        if match.keyword.requirement_group and match.status.value == "present"
    }
    critical_unsupported = [
        match.keyword.canonical
        for match in ats.matches
        if match.keyword.priority.value == "P0"
        and match.action.value == "do_not_add"
        and match.keyword.requirement_group not in satisfied_groups
    ]
    if ats.overall_score >= 75 and not critical_unsupported:
        verdict = "strong_match"
    elif ats.overall_score >= 50:
        verdict = "plausible_match_with_gaps"
    else:
        verdict = "weak_match"
    payload["decision_summary"] = action_counts
    payload["fit_assessment"] = {
        "verdict": verdict,
        "overall_score": ats.overall_score,
        "critical_unsupported_keywords": critical_unsupported,
    }
    return payload


def _markdown_cell(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def _render_keyword_report(document: dict) -> str:
    ats = document["ats"]
    fit = ats["fit_assessment"]
    lines = [
        "# JD 关键词与简历覆盖分析",
        "",
        f"- ATS 分数：**{ats['overall_score']}**",
        f"- 匹配判断：**{fit['verdict']}**",
        "- P0 且无法支持：" + (", ".join(fit["critical_unsupported_keywords"]) or "无"),
        "",
        "| JD 关键词 | 优先级 | 类别 | 当前简历 | 事实库证据 | 处理动作 |",
        "|---|---:|---|---|---|---|",
    ]
    for match in ats["matches"]:
        keyword = match["keyword"]
        facts = ", ".join(match["matched_fact_ids"]) or "—"
        group = keyword.get("requirement_group")
        keyword_name = keyword["canonical"] + (f" ({group})" if group else "")
        lines.append(
            "| "
            + " | ".join(
                _markdown_cell(value)
                for value in (
                    keyword_name,
                    keyword["priority"],
                    keyword["category"],
                    STATUS_LABELS[match["status"]],
                    facts,
                    ACTION_LABELS[match["action"]],
                )
            )
            + " |"
        )

    lines.extend(["", "## 逐关键词证据与评价", ""])
    for match in ats["matches"]:
        keyword = match["keyword"]["canonical"]
        lines.extend(
            [
                f"### {keyword}",
                "",
                f"- 当前状态：{STATUS_LABELS[match['status']]}",
                f"- 处理动作：{ACTION_LABELS[match['action']]}",
                "- 简历证据：" + ("；".join(match["resume_evidence"]) or "无"),
                "- 事实库证据：" + (", ".join(match["matched_fact_ids"]) or "无"),
                f"- 评价：{match['assessment']}",
                "",
            ]
        )
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="resume-agent",
        description="Local, fact-grounded resume tailoring pipeline.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version="resume-agent 0.1.0",
    )
    subparsers = parser.add_subparsers(dest="command")
    draft = subparsers.add_parser(
        "draft", help="Build a local draft using reviewed edits."
    )
    draft.add_argument("--candidate", type=Path, required=True)
    draft.add_argument("--job", type=Path, required=True)
    draft.add_argument("--output-dir", type=Path)
    analyze = subparsers.add_parser(
        "analyze", help="Analyze a JD and produce an explainable ATS report."
    )
    analyze.add_argument("--jd", type=Path, required=True)
    analyze.add_argument(
        "--resume-text",
        type=Path,
        help="Plain-text resume override.",
    )
    analyze.add_argument(
        "--resume-docx",
        type=Path,
        default=DEFAULT_RESUME,
        help="DOCX resume (default: original_resume.docx).",
    )
    analyze.add_argument("--facts", type=Path, default=DEFAULT_FACTS)
    analyze.add_argument("--taxonomy", type=Path, default=DEFAULT_TAXONOMY)
    analyze.add_argument("--output", type=Path)
    propose = subparsers.add_parser(
        "propose", help="Generate a fact-grounded tailoring proposal for review."
    )
    propose.add_argument("--jd", type=Path, required=True)
    source = propose.add_mutually_exclusive_group(required=True)
    source.add_argument("--model")
    source.add_argument("--edits", type=Path)
    propose.add_argument("--profile", type=Path, default=DEFAULT_PROFILE)
    propose.add_argument("--resume-text", type=Path)
    propose.add_argument("--resume-docx", type=Path, default=DEFAULT_RESUME)
    propose.add_argument("--facts", type=Path, default=DEFAULT_FACTS)
    propose.add_argument("--taxonomy", type=Path, default=DEFAULT_TAXONOMY)
    propose.add_argument("--master", type=Path, default=DEFAULT_MASTER)
    propose.add_argument(
        "--prompt", type=Path, default=Path("prompts/bullet_tailoring.md")
    )
    propose.add_argument("--max-bullets", type=int, default=10)
    propose.add_argument("--output", type=Path, required=True)
    approve = subparsers.add_parser(
        "approve", help="Create an explicit approval bound to a proposal hash."
    )
    approve.add_argument("--proposal", type=Path, required=True)
    selection = approve.add_mutually_exclusive_group(required=True)
    selection.add_argument("--all", action="store_true")
    selection.add_argument("--indexes", type=int, nargs="+")
    approve.add_argument("--reviewer", required=True)
    approve.add_argument("--notes", default="")
    approve.add_argument("--output", type=Path, required=True)
    render = subparsers.add_parser(
        "render", help="Render an approved proposal to a validated one-page PDF."
    )
    render.add_argument("--proposal", type=Path, required=True)
    render.add_argument("--approval", type=Path, required=True)
    render.add_argument("--profile", type=Path, default=DEFAULT_PROFILE)
    render.add_argument("--facts", type=Path, default=DEFAULT_FACTS)
    render.add_argument("--template", type=Path, default=DEFAULT_TEMPLATE)
    render.add_argument("--master", type=Path, default=DEFAULT_MASTER)
    render.add_argument("--output-dir", type=Path, required=True)
    return parser


def build_draft(args) -> None:
    settings = load_settings()
    if settings["review_mode"] != "post_generation" or not all(
        settings[key]
        for key in ("generate_pdf_automatically", "generate_diff_automatically")
    ):
        raise ValueError(
            "Automatic drafts disabled. Use analyze, propose, approve and render."
        )
    root = args.output_dir or Path(settings["public_output_dir"]) / args.job.name
    root.mkdir(parents=True, exist_ok=True)
    internal = root / settings["internal_artifact_subdir"]
    inputs = ["--facts", str(args.candidate / "experience_facts.yaml")]
    rendering = inputs + [
        "--profile",
        str(args.candidate / "resume_profile.yaml"),
        "--master",
        str(args.candidate / "master_resume.yaml"),
    ]
    job = [
        "--jd",
        str(args.job / "jd.txt"),
        "--resume-text",
        str(args.candidate / "resume.txt"),
    ]
    with tempfile.TemporaryDirectory(dir=root) as scratch:
        stage = Path(scratch)
        proposal = str(stage / "proposal.json")
        approval = str(stage / "approval.json")
        main(["analyze", *job, *inputs, "--output", str(stage / "analysis.json")])
        main(
            [
                "propose",
                *job,
                *rendering,
                "--edits",
                str(args.job / "edits.json"),
                "--max-bullets",
                "100",
                "--output",
                proposal,
            ]
        )
        main(
            [
                "approve",
                "--proposal",
                proposal,
                "--all",
                "--reviewer",
                "Automated draft",
                "--notes",
                "For local review only. No human sign-off.",
                "--output",
                approval,
            ]
        )
        main(
            [
                "render",
                *rendering,
                "--proposal",
                proposal,
                "--approval",
                approval,
                "--output-dir",
                str(stage),
            ],
            quiet=True,
        )
        report = json.loads((stage / "validation.json").read_text(encoding="utf-8"))
        gs = shutil.which("gs") or shutil.which("gswin64c")
        if gs:
            subprocess.run(
                [
                    gs,
                    "-q",
                    "-dSAFER",
                    "-dBATCH",
                    "-dNOPAUSE",
                    "-sDEVICE=png16m",
                    "-dTextAlphaBits=4",
                    "-dGraphicsAlphaBits=4",
                    "-r125",
                    f"-sOutputFile={stage / 'preview.png'}",
                    str(stage / "Resume.pdf"),
                ],
                check=True,
            )
        report["preview_generated"] = bool(gs)
        for key in ("tex_path", "pdf_path"):
            report[key] = str(internal / Path(report[key]).name)
        (stage / "validation.json").write_text(
            json.dumps(report, indent=2), encoding="utf-8"
        )
        shutil.copytree(stage, internal, dirs_exist_ok=True)
        if not gs:
            (internal / "preview.png").unlink(missing_ok=True)
        for name in settings["public_artifacts"]:
            shutil.copy2(stage / name, root / name)
    print(f"Local draft ready for review in {root} ({report['preset']})")


def main(argv=None, *, quiet=False) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "draft":
        build_draft(args)
        return
    if args.command is None:
        parser.print_help()
        return

    if args.command == "approve":
        proposal_document = json.loads(args.proposal.read_text(encoding="utf-8"))
        bullet_count = len(proposal_document.get("proposal", {}).get("bullets", []))
        indexes = range(bullet_count) if args.all else args.indexes
        approval = create_approval(
            proposal_document,
            indexes,
            reviewer=args.reviewer,
            notes=args.notes,
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(approval, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        return

    if args.command == "render":
        proposal_document = json.loads(args.proposal.read_text(encoding="utf-8"))
        approval = json.loads(args.approval.read_text(encoding="utf-8"))
        database = FactDatabase.load(args.facts)
        profile = load_profile(args.profile)
        master_resume = load_master_resume(args.master)
        context = build_render_context(
            proposal_document, approval, profile, database, master_resume
        )
        result = render_one_page_pdf(
            context=context,
            template_path=args.template,
            output_dir=args.output_dir,
        )
        report = {
            "status": "valid",
            "preset": result.preset,
            "tex_path": str(result.tex_path),
            "pdf_path": str(result.pdf_path),
            "pages": result.validation.pages,
            "missing_text": list(result.validation.missing_text),
            "removed_for_one_page": list(result.removed_bullet_ids),
            "shortened_for_one_page": list(result.shortened_bullet_ids),
        }
        (args.output_dir / "validation.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        diff_payload = {
            "changes": context["changes"],
            "skills": context.get("skill_changes"),
            "shortened_for_one_page": list(result.shortened_bullet_ids),
            "removed_for_one_page": list(result.removed_bullet_ids),
        }
        (args.output_dir / "diff.json").write_text(
            json.dumps(diff_payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        diff_lines = ["# Resume Diff", ""]
        for change in context["changes"]:
            diff_lines.extend(
                [
                    f"## {change['experience_id']} — proposal {change['proposal_index']}",
                    "",
                    f"Reason: {change['edit_reason']} — {change['positioning_rationale']}",
                    "Evidence: " + ", ".join(change["source_fact_ids"]),
                    "Target JD keywords: "
                    + (
                        ", ".join(change.get("target_keywords", []))
                        if change.get("target_keywords")
                        else "none"
                    ),
                    "",
                    "Before:",
                    *(f"- {text}" for text in change["before"]),
                    "",
                    "After:",
                    f"- {change['after']}",
                    "",
                ]
            )
        if context.get("skill_changes"):
            skill_change = context["skill_changes"]
            diff_lines.extend(["## Skills", "", "Before:"])
            diff_lines.extend(
                f"- **{item['label']}:** {', '.join(item['values'])}"
                for item in skill_change["before"]
            )
            diff_lines.extend(["", "After:"])
            diff_lines.extend(
                f"- **{item['label']}:** {', '.join(item['values'])}"
                for item in skill_change["after"]
            )
            diff_lines.append("")
        diff_lines.extend(["## Shortened only to satisfy one-page limit", ""])
        diff_lines.extend(
            f"- `{bullet_id}`" for bullet_id in result.shortened_bullet_ids
        )
        diff_lines.extend(["", "## Removed only to satisfy one-page limit", ""])
        diff_lines.extend(f"- `{bullet_id}`" for bullet_id in result.removed_bullet_ids)
        (args.output_dir / "diff.md").write_text(
            "\n".join(diff_lines) + "\n", encoding="utf-8"
        )
        if not quiet:
            print(json.dumps(report, indent=2, ensure_ascii=False))
        return

    taxonomy = KeywordTaxonomy.load(args.taxonomy)
    database = FactDatabase.load(args.facts)
    jd = analyze_jd(args.jd.read_text(encoding="utf-8"), taxonomy)
    resume_source = ""
    if args.resume_text:
        resume_source = args.resume_text.read_text(encoding="utf-8")
    elif args.resume_docx.exists():
        resume_source = extract_docx_text(args.resume_docx)
    visible = taxonomy.find_terms(resume_source)
    resume_keywords = tuple(term.canonical for term in visible)
    ats = analyze_ats(
        jd, resume_keywords, database, taxonomy, resume_text=resume_source
    )

    if args.command == "propose":
        master_resume = load_master_resume(args.master)
        proposal = generate_proposal(
            jd=jd,
            ats=ats,
            database=database,
            taxonomy=taxonomy,
            llm=LocalEdits(args.edits)
            if args.edits
            else OpenAIResponsesLLM(args.model),
            profile=load_profile(args.profile),
            jd_text=args.jd.read_text(encoding="utf-8"),
            prompt_path=args.prompt,
            master_resume=master_resume,
            max_bullets=args.max_bullets,
        )
        payload = {
            "status": "awaiting_human_approval",
            "model": args.model or "local-edits",
            "jd": asdict(jd),
            "ats_before": _ats_payload(ats),
            "proposal": asdict(proposal),
            "approval": {
                "status": "pending",
                "approved_bullet_indexes": [],
                "rejected_bullet_indexes": [],
                "notes": "",
            },
        }
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        return

    payload = {
        "jd": asdict(jd),
        "ats": _ats_payload(ats),
    }
    rendered = json.dumps(payload, indent=2, ensure_ascii=False)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
        (args.output.parent / "keyword_analysis.md").write_text(
            _render_keyword_report(payload) + "\n", encoding="utf-8"
        )
    else:
        print(rendered)


if __name__ == "__main__":
    main()
