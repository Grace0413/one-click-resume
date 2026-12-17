"""Portable regression tests. Every candidate and employer here is fictional."""

import json
import shutil
import subprocess

import pytest
import yaml
from pypdf import PdfReader

from resume_agent.cli import main

requires_tex = pytest.mark.skipif(
    not all(shutil.which(x) for x in ("latexmk", "xelatex")), reason="TeX tools needed"
)


@pytest.fixture
def sample(tmp_path):
    shutil.copytree("examples/candidate", tmp_path / "candidate")
    shutil.copytree("examples/backend", tmp_path / "job")
    return tmp_path


def draft(root):
    main(
        [
            "draft",
            "--candidate",
            str(root / "candidate"),
            "--job",
            str(root / "job"),
            "--output-dir",
            str(root / "result"),
        ]
    )


def read(root, relative):
    return json.loads((root / relative).read_text())


def write_edits(root, edits):
    (root / "job/edits.json").write_text(json.dumps(edits))


@requires_tex
def test_full_draft_matches_reference(sample):
    draft(sample)
    out = sample / "result"
    assert {p.name for p in out.iterdir()} == {
        "_internal",
        "Resume.pdf",
        "diff.md",
        "keyword_analysis.md",
    }
    report = read(out, "_internal/validation.json")
    assert report["preset"] == "normal"
    assert report["pages"] == 1
    assert not any(
        report[k]
        for k in ("missing_text", "removed_for_one_page", "shortened_for_one_page")
    )
    pdf = PdfReader(out / "Resume.pdf")
    expected = PdfReader("examples/expected_resume.pdf")
    text = pdf.pages[0].extract_text()
    assert text == expected.pages[0].extract_text()
    assert text.count("•") == 14 and text.count("Coursework") == 2
    assert "AWS" in text and "Cloud & Tools" in text and "Kubernetes" not in text
    assert "https://example.org/robin/replay" in [
        a.get_object()["/A"]["/URI"] for a in pdf.pages[0]["/Annots"]
    ]
    assert [c["edit_reason"] for c in read(out, "_internal/diff.json")["changes"]] == [
        "keyword",
        "role_positioning",
    ]
    if shutil.which("gs"):
        assert (out / "_internal/preview.png").is_file()

        def pixels(path):
            return subprocess.check_output(
                [
                    "gs",
                    "-q",
                    "-dBATCH",
                    "-dNOPAUSE",
                    "-sDEVICE=pgmraw",
                    "-r100",
                    "-sOutputFile=-",
                    str(path),
                ]
            )

        actual = pixels(out / "Resume.pdf")
        baseline = pixels("examples/expected_resume.pdf")
        assert len(actual) == len(baseline)
        assert sum(a != b for a, b in zip(actual, baseline)) / len(actual) < 0.005


@requires_tex
def test_skills_only_draft_without_optional_sections(sample):
    profile_path = sample / "candidate/resume_profile.yaml"
    profile = yaml.safe_load(profile_path.read_text())
    profile.pop("projects")
    profile["experience_ids"].remove("replay")
    profile["person"] = {"name": "Riley Example", "email": "riley@example.org"}
    for row in profile["education"]:
        row.pop("coursework")
        row.pop("gpa", None)
    profile_path.write_text(yaml.safe_dump(profile))
    master_path = sample / "candidate/master_resume.yaml"
    master = yaml.safe_load(master_path.read_text())
    del master["experiences"]["replay"]
    master_path.write_text(yaml.safe_dump(master))
    edits = read(sample, "job/edits.json")
    edits["reviewed_master_ids"] = [
        i for i in edits["reviewed_master_ids"] if not i.startswith("replay.")
    ]
    edits["bullets"] = []
    write_edits(sample, edits)
    draft(sample)
    text = PdfReader(sample / "result/Resume.pdf").pages[0].extract_text()
    assert text.count("•") == 11
    assert "REST APIs" in text
    for token in ("linkedin", "GPA", "Coursework", "PROJECT EXPERIENCE", "Robin Chen"):
        assert token not in text


@pytest.mark.parametrize(
    "case, message",
    [
        ("missing_review", "Review each"),
        ("wrong_experience", "same experience"),
        ("unsupported", "eligible"),
        ("unsupported_skill", "supported|fact"),
        ("unsafe_compact", "unsupported number"),
        ("invented_metric", "unresolved"),
        ("unapproved", "approved|unresolved"),
        ("missing_master", "experience_ids"),
    ],
)
def test_reject_before_publication(sample, case, message):
    edits = read(sample, "job/edits.json")
    edit = edits["bullets"][0]
    if case == "missing_review":
        edits["reviewed_master_ids"].pop()
    elif case == "wrong_experience":
        edit["replaces_master_bullet_ids"] = ["library.2"]
    elif case == "unsupported":
        edit["target_keywords"] = ["Kubernetes"]
    elif case == "unsupported_skill":
        edits["skill_groups"][0]["values"].append("Kubernetes")
    elif case == "unsafe_compact":
        edit["compact_text"] = "Saved 999 hours."
    elif case == "invented_metric":
        edit["text"] += " Saved 999 hours."
    elif case == "unapproved":
        path = sample / "candidate/experience_facts.yaml"
        facts = yaml.safe_load(path.read_text())
        facts["experiences"][2]["review_status"] = "pending_review"
        path.write_text(yaml.safe_dump(facts))
    elif case == "missing_master":
        path = sample / "candidate/resume_profile.yaml"
        path.write_text(path.read_text().replace("transit, ", ""))
    write_edits(sample, edits)
    with pytest.raises(ValueError, match=message):
        draft(sample)
    assert not (sample / "result/Resume.pdf").exists()


@requires_tex
def test_measured_overflow_retries_before_deleting(sample):
    edits = read(sample, "job/edits.json")
    edit = edits["bullets"][0]
    edit["compact_text"] = edit["text"]
    edit["text"] = (edit["text"] + " ") * 20
    write_edits(sample, edits)
    draft(sample)
    report = read(sample / "result", "_internal/validation.json")
    assert report["shortened_for_one_page"] == ["proposal.0"]
    assert report["removed_for_one_page"] == []
    assert report["pages"] == 1
