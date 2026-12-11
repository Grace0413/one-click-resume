from resume_agent.cli import _render_keyword_report


def test_keyword_report_is_human_readable() -> None:
    document = {
        "ats": {
            "overall_score": 80.0,
            "fit_assessment": {
                "verdict": "strong_match",
                "critical_unsupported_keywords": [],
            },
            "matches": [
                {
                    "keyword": {
                        "canonical": "Python",
                        "priority": "P0",
                        "category": "technical_skills",
                        "requirement_group": None,
                    },
                    "status": "present",
                    "action": "emphasize_existing",
                    "matched_fact_ids": ["example.python"],
                    "resume_evidence": ["Languages: Python"],
                    "assessment": "Already visible and important.",
                }
            ],
        }
    }

    report = _render_keyword_report(document)

    assert "JD 关键词与简历覆盖分析" in report
    assert "Python" in report
    assert "已包含" in report
    assert "Languages: Python" in report
