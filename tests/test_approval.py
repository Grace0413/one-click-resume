import pytest

from resume_agent.approval import ApprovalError, create_approval, verify_approval


def proposal_document() -> dict:
    return {
        "proposal": {
            "bullets": [
                {
                    "bullet": {
                        "text": "Built a supported system.",
                        "experience_id": "example.role",
                        "source_fact_ids": ["example.fact"],
                    },
                    "validation": {"issues": []},
                }
            ],
            "unsupported_keywords": [],
            "review_required": True,
        }
    }


def test_approval_is_bound_to_proposal_contents() -> None:
    proposal = proposal_document()
    approval = create_approval(proposal, [0], reviewer="Reviewer")

    assert verify_approval(proposal, approval) == (0,)

    proposal["proposal"]["bullets"][0]["bullet"]["text"] = "Changed later."
    with pytest.raises(ApprovalError, match="changed after approval"):
        verify_approval(proposal, approval)


def test_invalid_bullet_cannot_be_approved() -> None:
    proposal = proposal_document()
    proposal["proposal"]["bullets"][0]["validation"]["issues"] = [
        {"code": "UNSUPPORTED_NUMBER"}
    ]

    with pytest.raises(ApprovalError, match="unresolved"):
        create_approval(proposal, [0], reviewer="Reviewer")
