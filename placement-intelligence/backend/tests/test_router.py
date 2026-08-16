from app.orchestration.router import classify


def test_compare_intent():
    intent, _ = classify("compare Rubrik and Microsoft")
    assert intent == "company.compare"


def test_ctc_entity_extracted():
    intent, ent = classify("companies above 30 LPA")
    assert ent.get("ctc_min") == 30.0


def test_recommend_intent():
    intent, _ = classify("which companies are the best fit for me")
    assert intent == "recommendation"
