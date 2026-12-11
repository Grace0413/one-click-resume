from resume_agent.facts import FactDatabase
from resume_agent.models import ReviewStatus, TailoredBullet
from resume_agent.validation import validate_bullet


def approved_database() -> FactDatabase:
    return FactDatabase.from_mapping(
        {
            "metrics": [
                {"id": "example.metric", "value": "50%", "description": "Impact"}
            ],
            "experiences": [
                {
                    "id": "example.role",
                    "review_status": ReviewStatus.APPROVED,
                    "facts": [
                        {
                            "id": "example.fact",
                            "statement": "Built a Python service.",
                            "technologies": ["Python"],
                            "metric_ids": ["example.metric"],
                        }
                    ],
                }
            ],
        }
    )


def test_approved_supported_claim_is_renderable() -> None:
    bullet = TailoredBullet(
        text="Built a Python service, improving impact by 50%.",
        experience_id="example.role",
        source_fact_ids=("example.fact",),
        claimed_technologies=("Python",),
        claimed_metric_ids=("example.metric",),
    )

    assert validate_bullet(bullet, approved_database()).is_renderable


def test_unreferenced_technology_is_rejected() -> None:
    bullet = TailoredBullet(
        text="Built a Kubernetes service.",
        experience_id="example.role",
        source_fact_ids=("example.fact",),
        claimed_technologies=("Kubernetes",),
    )

    result = validate_bullet(bullet, approved_database())

    assert not result.is_renderable
    assert {issue.code for issue in result.issues} == {"UNSUPPORTED_TECHNOLOGY"}


def test_pending_fact_requires_review() -> None:
    database = FactDatabase.from_mapping(
        {
            "experiences": [
                {
                    "id": "example.role",
                    "review_status": "pending_review",
                    "facts": [
                        {"id": "example.fact", "statement": "Built a service."}
                    ],
                }
            ]
        }
    )
    bullet = TailoredBullet(
        text="Built a service.",
        experience_id="example.role",
        source_fact_ids=("example.fact",),
    )

    result = validate_bullet(bullet, database)

    assert {issue.code for issue in result.issues} == {"UNAPPROVED_FACT"}
