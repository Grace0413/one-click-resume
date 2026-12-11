from resume_agent.rendering import shorten_one_redundant_bullet


def test_redundant_wording_is_shortened_before_bullet_removal() -> None:
    context = {
        "experiences": [
            {
                "bullets": [
                    {
                        "id": "low.priority",
                        "text": "A verbose but factual bullet with redundant wording.",
                        "compact_text": "A concise factual bullet.",
                        "priority": 1,
                        "source": "master",
                    },
                    {
                        "id": "high.priority",
                        "text": "Important content.",
                        "compact_text": None,
                        "priority": 5,
                        "source": "proposal",
                    },
                ]
            }
        ]
    }
    shortened = []

    assert shorten_one_redundant_bullet(context, shortened)
    assert context["experiences"][0]["bullets"][0]["text"] == (
        "A concise factual bullet."
    )
    assert shortened == ["low.priority"]
