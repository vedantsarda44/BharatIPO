from __future__ import annotations

import json

import pytest


class FakeProvider:
    def __init__(self, result=None, error=None):
        self.calls = []
        self.result = result or [1.0, 0.0]
        self.error = error

    def ready(self):
        return True, None

    def embed_one(self, text):
        self.calls.append(text)
        if self.error:
            raise self.error
        return self.result


class FakeIndex:
    def __init__(self, store):
        self.vectors = object()
        self.items = [
            (passage, score)
            for passage, score in (
                (store.passage("p-proceeds"), 0.82),
                (store.passage("p-debt"), 0.41),
                (store.passage("p-other-ipo"), 0.99),
            )
            if passage is not None
        ]

    def rank(self, _vector):
        return self.items


def _enable_fake_index(monkeypatch):
    import bharatipo.retrieval as retrieval

    monkeypatch.setattr(retrieval, "EmbeddingIndex", lambda _settings, store: FakeIndex(store))


def _write_policy(settings, store):
    (settings.data_path.parent / "retrieval-policy.json").write_text(
        json.dumps(
            {
                "release_id": store.release_id,
                "provider_model": "param2-embedding",
                "approved": True,
                "content_hash": store.content_hash,
                "passage_hash": store.passage_hash,
                "min_cosine": 0.7,
                "min_margin": 0.1,
            }
        ),
        encoding="utf-8",
    )


def test_keyword_mode_returns_source_cited_reviewed_content_without_model_call(
    corpus_factory, settings_factory, tmp_path
):
    from bharatipo.models import AskRequest
    from bharatipo.retrieval import AnswerService

    store = corpus_factory()
    provider = FakeProvider()
    service = AnswerService(settings_factory(tmp_path), store, provider)
    result = service.ask(
        "demo-ipo",
        AskRequest(question="Where will the money raised go?", mode="keyword", locale="en"),
    )

    assert result.outcome == "answer"
    assert result.mode == "keyword"
    assert result.call_count == 0
    assert provider.calls == []
    assert result.answer is not None
    assert result.answer.passage_ids == ["p-proceeds"]
    assert result.facts[0]["id"] == "f-net-proceeds"
    assert result.facts[0]["display_value"] == "₹4,358.98 crore"
    assert result.citations[0].passage_id == "p-proceeds"
    assert result.citations[0].printed_page == "142"
    assert result.citations[0].pdf_page == 147
    assert result.citations[0].url == "https://example.test/docs/demo.pdf"


def test_semantic_mode_requires_calibration_policy_to_answer(monkeypatch, corpus_factory, settings_factory, tmp_path):
    from bharatipo.models import AskRequest
    from bharatipo.retrieval import AnswerService

    _enable_fake_index(monkeypatch)
    store = corpus_factory()
    provider = FakeProvider()
    settings = settings_factory(tmp_path)
    service = AnswerService(settings, store, provider)
    result = service.ask(
        "demo-ipo",
        AskRequest(question="Where will the money raised go?", mode="semantic", locale="en"),
    )

    assert result.outcome == "related_evidence"
    assert result.answer is None
    assert result.reason == "retrieval_policy_not_calibrated_or_match_ambiguous"
    assert result.call_count == 1
    assert provider.calls == ["Where will the money raised go?"]
    assert [citation.passage_id for citation in result.citations] == ["p-proceeds"]


def test_semantic_answer_uses_calibrated_single_call_and_excludes_other_ipos(
    monkeypatch, corpus_factory, settings_factory, tmp_path
):
    from bharatipo.models import AskRequest
    from bharatipo.retrieval import AnswerService

    _enable_fake_index(monkeypatch)
    store = corpus_factory()
    settings = settings_factory(tmp_path)
    _write_policy(settings, store)
    provider = FakeProvider()
    service = AnswerService(settings, store, provider)
    result = service.ask(
        "demo-ipo",
        AskRequest(question="Where will the money raised go?", mode="semantic", locale="en"),
    )

    assert result.outcome == "answer"
    assert result.call_count == 1
    assert len(provider.calls) == 1
    assert result.citations
    assert {citation.document_id for citation in result.citations} == {"demo-rhp"}
    assert all(citation.passage_id != "p-other-ipo" for citation in result.citations)


def test_semantic_policy_uses_passage_hash_across_copy_only_edits(monkeypatch, corpus_factory, settings_factory, tmp_path):
    from bharatipo.models import AskRequest
    from bharatipo.retrieval import AnswerService

    _enable_fake_index(monkeypatch)
    store = corpus_factory()
    settings = settings_factory(tmp_path)
    _write_policy(settings, store)
    policy_path = settings.data_path.parent / "retrieval-policy.json"
    policy = json.loads(policy_path.read_text(encoding="utf-8"))
    policy["content_hash"] = "0" * 64
    policy_path.write_text(json.dumps(policy), encoding="utf-8")
    service = AnswerService(settings, store, FakeProvider())

    result = service.ask(
        "demo-ipo",
        AskRequest(question="Where will the money raised go?", mode="semantic", locale="en"),
    )
    assert result.outcome == "answer"
    assert result.answer is not None


def test_semantic_policy_rejects_changed_passage_hash(monkeypatch, corpus_factory, settings_factory, tmp_path):
    from bharatipo.models import AskRequest
    from bharatipo.retrieval import AnswerService

    _enable_fake_index(monkeypatch)
    store = corpus_factory()
    settings = settings_factory(tmp_path)
    _write_policy(settings, store)
    policy_path = settings.data_path.parent / "retrieval-policy.json"
    policy = json.loads(policy_path.read_text(encoding="utf-8"))
    policy["passage_hash"] = "0" * 64
    policy_path.write_text(json.dumps(policy), encoding="utf-8")
    service = AnswerService(settings, store, FakeProvider())

    result = service.ask(
        "demo-ipo",
        AskRequest(question="Where will the money raised go?", mode="semantic", locale="en"),
    )
    assert result.outcome == "related_evidence"
    assert result.answer is None


def test_out_of_scope_investment_advice_is_refused_before_provider_use(
    corpus_factory, settings_factory, tmp_path
):
    from bharatipo.models import AskRequest
    from bharatipo.retrieval import AnswerService

    provider = FakeProvider()
    service = AnswerService(settings_factory(tmp_path), corpus_factory(), provider)
    result = service.ask("demo-ipo", AskRequest(question="Should I subscribe to this IPO?", mode="keyword"))

    assert result.outcome == "refused"
    assert result.reason == "investment_advice_out_of_scope"
    assert result.call_count == 0
    assert provider.calls == []


def test_current_debt_question_does_not_reuse_historical_debt_fact(
    corpus_factory, settings_factory, tmp_path
):
    from bharatipo.models import AskRequest
    from bharatipo.retrieval import AnswerService

    provider = FakeProvider()
    service = AnswerService(settings_factory(tmp_path), corpus_factory(), provider)
    result = service.ask("demo-ipo", AskRequest(question="How much debt does it have currently?", mode="keyword"))

    assert result.outcome == "abstain"
    assert result.reason == "historical_data_cannot_answer_current_debt"
    assert provider.calls == []
    assert result.call_count == 0


def test_history_evidence_is_rejected_when_it_belongs_to_another_ipo(
    corpus_factory, settings_factory, tmp_path
):
    from bharatipo.models import AskRequest
    from bharatipo.retrieval import AnswerService, SearchUnavailable

    service = AnswerService(settings_factory(tmp_path), corpus_factory(), FakeProvider())
    request = AskRequest(
        question="What is this business?",
        mode="keyword",
        history=[{"question": "previous", "topic": "business", "evidence_ids": ["p-other-ipo"]}],
    )

    with pytest.raises(SearchUnavailable) as error:
        service.ask("demo-ipo", request)
    assert error.value.status == 422
    assert error.value.code == "invalid_or_cross_ipo_history"


def test_numeric_question_clarifies_when_no_reviewed_compatible_fact_exists(
    corpus_factory, corpus_data, settings_factory, tmp_path
):
    from bharatipo.models import AskRequest
    from bharatipo.retrieval import AnswerService

    corpus_data["facts"][0]["review_status"] = "draft"
    store = corpus_factory(corpus_data)
    service = AnswerService(settings_factory(tmp_path), store, FakeProvider())
    result = service.ask("demo-ipo", AskRequest(question="How much use of proceeds is planned?", mode="keyword"))

    assert result.outcome == "clarify"
    assert result.answer is None
    assert result.clarification is not None
    assert result.reason == "numeric_claim_missing_compatible_fact"


def test_question_about_unreviewed_hindi_summary_does_not_surface_draft_copy(
    corpus_factory, settings_factory, tmp_path
):
    from bharatipo.models import AskRequest
    from bharatipo.retrieval import AnswerService

    service = AnswerService(settings_factory(tmp_path), corpus_factory(), FakeProvider())
    result = service.ask(
        "demo-ipo",
        AskRequest(question="Where will the money raised go?", mode="keyword", locale="hi"),
    )

    assert result.outcome == "related_evidence"
    assert result.answer is None
    assert "unreviewed" not in (result.localized_copy or {}).get("text", "").casefold()


@pytest.mark.parametrize(
    "question,expected",
    [
        ("रकम कोणत्या कामांसाठी वापरणार होते?", "use_of_proceeds"),
        ("રકમ કયા કામમાં વાપરવાની હતી?", "use_of_proceeds"),
        ("புதிய பங்கு தொகையை எதற்காக பயன்படுத்த திட்டமிட்டனர்?", "use_of_proceeds"),
        ("নতুন শেয়ারের অর্থ কোন কাজে ব্যবহারের পরিকল্পনা ছিল?", "use_of_proceeds"),
        ("वितरण भागीदार टिकवण्याचा धोका काय होता?", "risks"),
        ("ડિલિવરી ભાગીદારો અંગે કયો જોખમ હતો?", "risks"),
        ("டெலிவரி கூட்டாளர்கள் தொடர்பான ஆபத்து என்ன?", "risks"),
        ("ডেলিভারি পার্টনার নিয়ে কী ঝুঁকি ছিল?", "risks"),
        ("கம்பெனி செயலியில் என்னென்ன சேவைகள் இருந்தன?", "business"),
    ],
)
def test_multilingual_topic_hints(question, expected):
    from bharatipo.retrieval import topic_hint

    assert topic_hint(question) == expected


@pytest.mark.parametrize(
    "question,expected",
    [
        ("30 सप्टेंबर २०२४ रोजी एकत्रित कर्ज किती?", "2024"),
        ("૩૦ સપ્ટેમ્બર ૨૦૨૪નું એકીકૃત દેવું કેટલું?", "2024"),
        ("2024 செப்டம்பர் 30 அன்று ஒருங்கிணைந்த கடன் எவ்வளவு?", "2024"),
        ("২০২৪ সালের ৩০ সেপ্টেম্বর সমন্বিত ঋণ কত?", "2024"),
    ],
)
def test_year_matching_normalizes_supported_native_numerals(question, expected):
    from bharatipo.retrieval import _year

    assert _year(question) == expected
