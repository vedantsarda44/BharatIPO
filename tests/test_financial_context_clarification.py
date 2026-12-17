from __future__ import annotations


def test_standalone_and_issuer_only_questions_map_to_issuer_basis():
    from bharatipo.retrieval import _basis

    assert _basis("standalone borrowings") == "issuer only"
    assert _basis("issuer only") == "issuer only"
    assert _basis("parent only debt") == "issuer only"


def test_subsidiary_only_wording_maps_to_subsidiaries_basis():
    from bharatipo.retrieval import _basis

    assert _basis("subsidiaries only") == "subsidiaries only"
    assert _basis("subsidiary-only borrowings") == "subsidiaries only"
    assert _basis("subsidiary level debt") == "subsidiaries only"
    assert _basis("subsidiaries") == "subsidiaries only"


def test_two_area_risk_question_clarifies_with_choices_for_both_groups(
    corpus_factory, corpus_data, settings_factory, tmp_path
):
    from bharatipo.models import AskRequest
    from bharatipo.retrieval import AnswerService

    corpus_data["passages"].extend(
        [
            {
                "id": "p-risk-delivery",
                "ipo_id": "demo-ipo",
                "document_id": "demo-rhp",
                "section": "Risk Factors",
                "printed_page": 37,
                "pdf_page": 42,
                "language": "en",
                "topic": "risks",
                "answer_group": "delivery_network",
                "subject": "Demo Limited",
                "basis": "not_applicable",
                "period_end": None,
                "text": "Risks include the potential impact of delivery partner availability on operations.",
                "review_status": "approved",
            },
            {
                "id": "p-risk-stores",
                "ipo_id": "demo-ipo",
                "document_id": "demo-rhp",
                "section": "Risk Factors",
                "printed_page": 38,
                "pdf_page": 43,
                "language": "en",
                "topic": "risks",
                "answer_group": "dark_store_operations",
                "subject": "Demo Limited",
                "basis": "not_applicable",
                "period_end": None,
                "text": "Risks include higher dark store operating costs and capacity constraints.",
                "review_status": "approved",
            },
        ]
    )
    store = corpus_factory(corpus_data)
    service = AnswerService(settings_factory(tmp_path), store)

    result = service.ask(
        "demo-ipo",
        AskRequest(
            question="What risks were disclosed about delivery partners and dark stores?",
            locale="en",
            mode="keyword",
        ),
    )

    assert result.outcome == "clarify"
    assert result.answer is None
    assert result.reason == "multiple_risk_topics_need_narrowing"
    assert result.clarification is not None
    assert {choice.id for choice in result.clarification.choices} == {
        "delivery_network",
        "dark_store_operations",
    }
    assert {citation.passage_id for citation in result.citations} == {
        "p-risk-delivery",
        "p-risk-stores",
    }
