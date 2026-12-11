from pathlib import Path

from resume_agent.jd import analyze_jd
from resume_agent.keywords import KeywordTaxonomy
from resume_agent.models import Priority


ROOT = Path(__file__).resolve().parents[1]


def test_jd_analysis_extracts_metadata_keywords_and_priorities() -> None:
    taxonomy = KeywordTaxonomy.load(ROOT / "data" / "keyword_taxonomy.yaml")
    text = (ROOT / "tests" / "fixtures" / "sample_jd.txt").read_text()

    result = analyze_jd(text, taxonomy)
    keywords = {item.canonical: item for item in result.keywords}

    assert result.metadata.company == "Example AI"
    assert result.metadata.title == "Machine Learning Engineer"
    assert result.metadata.experience_requirement == "1-2 years of experience"
    assert keywords["Python"].priority is Priority.P0
    assert keywords["Kubernetes"].priority is Priority.P1
    assert keywords["ML infrastructure"].category == "systems_concepts"
    assert len(result.responsibility_sentences) == 2
