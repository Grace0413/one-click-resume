"""Deterministic LaTeX rendering and one-page PDF validation."""

from __future__ import annotations

from dataclasses import dataclass
from copy import deepcopy
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from pypdf import PdfReader

from .approval import verify_approval
from .facts import FactDatabase
from .master_resume import apply_approved_edits, MasterBullet
from .models import ReviewStatus


@dataclass(frozen=True)
class RenderPreset:
    name: str
    margin: str
    font_size: str
    line_height: str
    item_sep: str
    section_before: str
    section_after: str


@dataclass(frozen=True)
class PDFValidation:
    pages: int
    missing_text: tuple[str, ...]

    @property
    def is_valid(self) -> bool:
        return self.pages == 1 and not self.missing_text


@dataclass(frozen=True)
class RenderResult:
    tex_path: Path
    pdf_path: Path
    preset: str
    validation: PDFValidation
    removed_bullet_ids: tuple[str, ...] = ()
    shortened_bullet_ids: tuple[str, ...] = ()


PRESETS = (
    RenderPreset("normal", "0.45in", "10", "11.5", "1.5pt", "5pt", "3pt"),
    RenderPreset("compact", "0.40in", "9.8", "11.0", "1pt", "4pt", "2pt"),
    RenderPreset("tight", "0.36in", "9.5", "10.6", "0.5pt", "3pt", "1.5pt"),
)


def latex_escape(value: Any) -> str:
    text = str(value)
    replacements = {
        "\\": r"\textbackslash{}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
    }
    return "".join(replacements.get(character, character) for character in text)


def format_date(value: Any) -> str:
    text = str(value)
    match = re.fullmatch(r"(\d{4})-(\d{2})", text)
    if not match:
        return latex_escape(text)
    months = (
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December",
    )
    return f"{months[int(match.group(2)) - 1]} {match.group(1)}"


def _environment(template_dir: Path) -> Environment:
    environment = Environment(
        loader=FileSystemLoader(template_dir),
        undefined=StrictUndefined,
        autoescape=False,
        variable_start_string="<<",
        variable_end_string=">>",
        block_start_string="<%",
        block_end_string="%>",
        comment_start_string="<#",
        comment_end_string="#>",
        keep_trailing_newline=True,
    )
    environment.filters["tex"] = latex_escape
    environment.filters["datefmt"] = format_date
    return environment


def build_render_context(
    proposal_document: dict[str, Any],
    approval: dict[str, Any],
    profile: dict[str, Any],
    database: FactDatabase,
    master_resume: dict[str, tuple[MasterBullet, ...]],
) -> dict[str, Any]:
    indexes = verify_approval(proposal_document, approval)
    grouped, changes = apply_approved_edits(
        master_resume, proposal_document, indexes
    )

    experiences = []
    profile_order = profile.get("experience_ids", [])
    for experience_id in profile_order:
        if experience_id not in grouped:
            continue
        record = database.experiences[experience_id]
        experiences.append(
            {
                "organization": record.organization,
                "title": record.title,
                "location": record.location,
                "start_date": record.start_date,
                "end_date": record.end_date,
                "bullets": grouped[experience_id],
            }
        )
    if not experiences:
        raise ValueError("No approved bullets map to profile experiences.")

    education = []
    for item in profile.get("education", []):
        education.append(
            {
                **item,
                "gpa": item.get("gpa"),
                "details": item.get("details", []),
            }
        )
    skill_labels = {
        "languages": "Languages",
        "ml_dl": "ML / DL",
        "backend_data": "Web / Data",
        "cloud_tools": "Cloud / Tools",
    }
    baseline_skills = [
        (skill_labels.get(key, key.replace("_", " ").title()), values)
        for key, values in profile.get("skills", {}).items()
    ]
    skills, skill_changes = _resolve_skills_override(
        proposal_document, baseline_skills, profile, database
    )
    return {
        "person": profile["person"],
        "education": education,
        "experiences": experiences,
        "skills": skills,
        "changes": changes,
        "skill_changes": skill_changes,
    }


def _resolve_skills_override(
    proposal_document: dict[str, Any],
    baseline_skills: list[tuple[str, list[str]]],
    profile: dict[str, Any],
    database: FactDatabase,
) -> tuple[list[tuple[str, list[str]]], dict[str, Any] | None]:
    """Validate and apply an application-specific Skills section."""

    payload = proposal_document.get("proposal", {}).get("skills")
    if payload is None:
        return baseline_skills, None
    categories = payload.get("categories")
    provenance = payload.get("source_fact_ids", {})
    if not isinstance(categories, list) or not categories:
        raise ValueError("Skills override must contain at least one category.")

    approved_profile_skills = {
        str(value).casefold()
        for values in profile.get("skills", {}).values()
        for value in values
    }
    resolved: list[tuple[str, list[str]]] = []
    seen: set[str] = set()
    for category in categories:
        label = str(category.get("label", "")).strip()
        values = category.get("values")
        if not label or not isinstance(values, list) or not values:
            raise ValueError("Every Skills category needs a label and values.")
        clean_values: list[str] = []
        for raw_value in values:
            value = str(raw_value).strip()
            key = value.casefold()
            if not value or key in seen:
                raise ValueError(f"Invalid or duplicate tailored skill: {value}")
            seen.add(key)
            if key not in approved_profile_skills:
                fact_ids = provenance.get(value, [])
                if not fact_ids:
                    raise ValueError(
                        f"Tailored skill lacks approved profile or fact support: {value}"
                    )
                supported = False
                for fact_id in fact_ids:
                    fact = database.facts.get(fact_id)
                    if fact is None or fact.review_status is not ReviewStatus.APPROVED:
                        raise ValueError(
                            f"Tailored skill cites an unknown or unapproved fact: {fact_id}"
                        )
                    supported = supported or key in {
                        technology.casefold() for technology in fact.technologies
                    }
                if not supported:
                    raise ValueError(
                        f"Tailored skill is not supported by cited facts: {value}"
                    )
            clean_values.append(value)
        resolved.append((label, clean_values))

    return resolved, {
        "before": [
            {"label": label, "values": list(values)}
            for label, values in baseline_skills
        ],
        "after": [
            {"label": label, "values": list(values)}
            for label, values in resolved
        ],
    }


def render_latex(
    context: dict[str, Any], template_path: str | Path, preset: RenderPreset
) -> str:
    template_path = Path(template_path)
    template = _environment(template_path.parent).get_template(template_path.name)
    return template.render(**context, **preset.__dict__)


def validate_pdf(path: str | Path, expected_text: tuple[str, ...]) -> PDFValidation:
    reader = PdfReader(path)
    extracted = "\n".join(page.extract_text() or "" for page in reader.pages)
    normalized = "".join(character for character in extracted.casefold() if character.isalnum())
    missing = tuple(
        value
        for value in expected_text
        if "".join(
            character for character in value.casefold() if character.isalnum()
        )
        not in normalized
    )
    return PDFValidation(pages=len(reader.pages), missing_text=missing)


def render_one_page_pdf(
    *,
    context: dict[str, Any],
    template_path: str | Path,
    output_dir: str | Path,
) -> RenderResult:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    working = deepcopy(context)
    removed: list[str] = []
    shortened: list[str] = []
    last_validation: PDFValidation | None = None
    last_log = ""
    with tempfile.TemporaryDirectory(prefix="resume-agent-") as temp_name:
        temp_dir = Path(temp_name)
        while any(item["bullets"] for item in working["experiences"]):
            expected = (
                working["person"]["name"],
                *(item["organization"] for item in working["experiences"] if item["bullets"]),
                *(
                    (str(working["skills"][-1][1][-1]),)
                    if working.get("skills") and working["skills"][-1][1]
                    else ()
                ),
            )
            for preset in PRESETS:
                tex = render_latex(working, template_path, preset)
                source = temp_dir / "resume.tex"
                source.write_text(tex, encoding="utf-8")
                process = subprocess.run(
                    [
                        "latexmk", "-xelatex", "-interaction=nonstopmode",
                        "-halt-on-error", "resume.tex",
                    ],
                    cwd=temp_dir,
                    text=True,
                    capture_output=True,
                    check=False,
                )
                last_log = process.stdout + process.stderr
                if process.returncode != 0:
                    raise RuntimeError(
                        f"LaTeX compilation failed:\n{last_log[-4000:]}"
                    )
                pdf = temp_dir / "resume.pdf"
                last_validation = validate_pdf(pdf, expected)
                if last_validation.is_valid:
                    tex_output = output_dir / "tailored_resume.tex"
                    pdf_output = output_dir / "Resume.pdf"
                    shutil.copy2(source, tex_output)
                    shutil.copy2(pdf, pdf_output)
                    return RenderResult(
                        tex_output,
                        pdf_output,
                        preset.name,
                        last_validation,
                        tuple(removed),
                        tuple(shortened),
                    )
            if shorten_one_redundant_bullet(working, shortened):
                continue
            candidates = [
                (bullet, experience_index, bullet_index)
                for experience_index, experience in enumerate(working["experiences"])
                for bullet_index, bullet in enumerate(experience["bullets"])
            ]
            if not candidates:
                break
            bullet, experience_index, bullet_index = min(
                candidates,
                key=lambda item: (
                    item[0]["priority"],
                    0 if item[0]["source"] == "master" else 1,
                    -item[1],
                    -item[2],
                ),
            )
            removed.append(bullet["id"])
            del working["experiences"][experience_index]["bullets"][bullet_index]
            working["experiences"] = [
                item for item in working["experiences"] if item["bullets"]
            ]
    pages = last_validation.pages if last_validation else "unknown"
    missing = last_validation.missing_text if last_validation else ()
    raise RuntimeError(
        f"Unable to produce a valid one-page resume; pages={pages}, missing={missing}. "
        "Reduce or shorten approved content instead of shrinking below safety limits."
    )


def shorten_one_redundant_bullet(
    context: dict[str, Any], shortened_ids: list[str]
) -> bool:
    """Apply one prevalidated compact wording variant, lowest priority first."""

    candidates = [
        (bullet, experience_index, bullet_index)
        for experience_index, experience in enumerate(context["experiences"])
        for bullet_index, bullet in enumerate(experience["bullets"])
        if bullet.get("compact_text")
        and bullet["text"] != bullet["compact_text"]
    ]
    if not candidates:
        return False
    bullet, _, _ = min(
        candidates,
        key=lambda item: (
            item[0]["priority"],
            0 if item[0]["source"] == "master" else 1,
            -item[1],
            -item[2],
        ),
    )
    bullet["text"] = bullet["compact_text"]
    shortened_ids.append(bullet["id"])
    return True
