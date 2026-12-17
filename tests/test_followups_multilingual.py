from __future__ import annotations

import json


class NoNetworkProvider:
    def __init__(self):
        self.calls = []

    def ready(self):
        return True, None

    def embed_one(self, text):
        self.calls.append(text)
        return [1.0, 0.0]


def _write_calibration_policy(settings, store, *, min_cosine=0.7, min_margin=0.1):
    (settings.data_path.parent / "retrieval-policy.json").write_text(
        json.dumps(
            {
                "release_id": store.release_id,
                "provider_model": "param2-embedding",
                "approved": True,
                "content_hash": store.content_hash,
                "min_cosine": min_cosine,
                "min_margin": min_margin,
            }
        ),
        encoding="utf-8",
    )


def test_short_follow_up_uses_latest_validated_passage_and_ignores_history_topic(
    monkeypatch, corpus_factory, settings_factory, tmp_path
):
    import bharatipo.retrieval as retrieval
    from bharatipo.models import AskRequest
    from bharatipo.retrieval import AnswerService

    store = corpus_factory()

    class FollowUpIndex:
        vectors = object()

        def __init__(self, _settings, _store):
            pass

        def rank(self, _query_vector):
            return [
                (store.passage("p-debt"), 0.91),
                (store.passage("p-proceeds"), 0.88),
                (store.passage("p-other-ipo"), 0.99),
            ]

    monkeypatch.setattr(retrieval, "EmbeddingIndex", FollowUpIndex)
    settings = settings_factory(tmp_path)
    _write_calibration_policy(settings, store)
    provider = NoNetworkProvider()
    service = AnswerService(settings, store, provider)
    request = AskRequest(
        question="And this?",
        mode="semantic",
        locale="en",
        history=[
            {"question": "Where will funds go?", "topic": "debt", "evidence_ids": ["p-proceeds"]},
            {"question": "What is outstanding?", "topic": "use_of_proceeds", "evidence_ids": ["p-debt"]},
        ],
    )

    result = service.ask("demo-ipo", request)

    assert result.outcome == "localized_explanation"
    assert result.answer is not None
    assert result.answer.passage_ids == ["p-debt"]
    assert [citation.passage_id for citation in result.citations] == ["p-debt"]
    assert result.call_count == 1
    assert provider.calls == ["And this?"]


def test_calibration_compares_selected_group_to_unfiltered_runner_up_and_rejects_narrow_margin(
    monkeypatch, corpus_factory, corpus_data, settings_factory, tmp_path
):
    import bharatipo.retrieval as retrieval
    from bharatipo.models import AskRequest
    from bharatipo.retrieval import AnswerService

    corpus_data["passages"].append(
        {
            "id": "p-conditions",
            "ipo_id": "demo-ipo",
            "document_id": "demo-rhp",
            "section": "Objects of the Offer",
            "printed_page": 144,
            "pdf_page": 149,
            "language": "en",
            "topic": "use_of_proceeds",
            "answer_group": "deployment_conditions",
            "subject": "Demo Limited",
            "basis": "not_applicable",
            "period_end": "2024-09-30",
            "text": "If proceeds remain after issue expenses, the balance may be used for general corporate purposes subject to the stated cap.",
            "review_status": "approved",
        }
    )
    corpus_data["summaries"].append(
        {
            "ipo_id": "demo-ipo",
            "locale": "en",
            "topic": "deployment_conditions",
            "text": "The offer document sets conditions and a cap for this use of proceeds.",
            "review_status": "approved",
            "source_passage_ids": ["p-conditions"],
            "fact_ids": [],
        }
    )
    store = corpus_factory(corpus_data)

    class CloseGroupsIndex:
        vectors = object()

        def __init__(self, _settings, _store):
            pass

        def rank(self, _query_vector):
            return [
                (store.passage("p-conditions"), 0.80),
                (store.passage("p-proceeds"), 0.79),
                (store.passage("p-debt"), 0.30),
            ]

    monkeypatch.setattr(retrieval, "EmbeddingIndex", CloseGroupsIndex)
    settings = settings_factory(tmp_path)
    _write_calibration_policy(settings, store, min_cosine=0.7, min_margin=0.1)
    service = AnswerService(settings, store, NoNetworkProvider())

    candidates = [
        (store.passage("p-conditions"), 0.80),
        (store.passage("p-proceeds"), 0.79),
    ]
    assert service._passes_calibration(candidates, "deployment_conditions") is False
    assert service._passes_calibration(candidates[:1], "deployment_conditions") is True

    result = service.ask(
        "demo-ipo",
        AskRequest(
            question="Where will the money raised go, and is there a cap?",
            mode="semantic",
            locale="en",
        ),
    )

    assert result.outcome == "related_evidence"
    assert result.answer is None
    assert result.reason == "retrieval_policy_not_calibrated_or_match_ambiguous"
    assert [citation.passage_id for citation in result.citations] == ["p-conditions"]


def test_devanagari_tokenization_preserves_vowel_signs_and_hindi_proceeds_intent():
    from bharatipo.retrieval import normalize_tokens, topic_hint

    assert normalize_tokens("कहाँ जाएगी रकम") == ["कहाँ", "जाएगी", "रकम"]
    assert topic_hint("आईपीओ की रकम का उपयोग कहाँ होगा?") == "use_of_proceeds"
