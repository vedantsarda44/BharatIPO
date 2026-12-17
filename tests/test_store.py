from __future__ import annotations

import json

import pytest


def test_store_exposes_only_approved_passages_facts_summaries_and_terms(corpus_factory):
    store = corpus_factory()

    assert [p["id"] for p in store.passages("demo-ipo")] == ["p-debt", "p-proceeds"]
    assert {p["id"] for p in store.passages("demo-ipo", approved_only=False)} == {
        "p-debt", "p-proceeds", "p-draft"
    }
    assert [fact["id"] for fact in store.facts("demo-ipo")] == ["f-net-proceeds"]
    assert store.summary("demo-ipo", "hi", "use_of_proceeds") is None
    assert store.summaries("demo-ipo", "hi") == []
    assert store.term("net-proceeds-hi", "hi") is None
    assert store.terms("hi") == []


def test_store_filters_fact_ids_by_ipo_and_approval(corpus_factory):
    store = corpus_factory()

    assert store.facts("demo-ipo", ["f-net-proceeds", "f-draft"]) == [
        store.facts("demo-ipo")[0]
    ]
    assert store.facts("demo-ipo", []) == []
    assert store.facts("other-ipo") == []


def test_store_rejects_manifest_hash_mismatch(tmp_path, corpus_data):
    from bharatipo.store import CorpusStore

    content_path = tmp_path / "content.json"
    content_path.write_text(json.dumps(corpus_data), encoding="utf-8")
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(
        json.dumps({"release_id": "test-release-1", "content_sha256": "0" * 64}), encoding="utf-8"
    )

    with pytest.raises(ValueError, match="content manifest hash mismatch"):
        CorpusStore(content_path, tmp_path / "store.sqlite3", manifest_path)


def test_store_accepts_matching_manifest_and_stable_canonical_hash(tmp_path, corpus_data):
    from bharatipo.store import CorpusStore, canonical_hash

    content_path = tmp_path / "content.json"
    content_path.write_text(json.dumps(corpus_data), encoding="utf-8")
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(
        json.dumps({"release_id": "test-release-1", "content_sha256": canonical_hash(corpus_data)}),
        encoding="utf-8",
    )
    store = CorpusStore(content_path, tmp_path / "store.sqlite3", manifest_path)

    assert store.release_id == "test-release-1"
    assert len(store.content_hash) == 64
    reordered = dict(reversed(list(corpus_data.items())))
    assert canonical_hash(reordered) == store.content_hash


def test_store_rejects_passage_that_crosses_ipo_scope(corpus_factory, corpus_data):
    broken = json.loads(json.dumps(corpus_data))
    broken["passages"][0]["ipo_id"] = "other-ipo"

    with pytest.raises(ValueError, match="crosses IPO scope"):
        corpus_factory(broken)


def test_store_rejects_fact_with_unknown_source(corpus_factory, corpus_data):
    broken = json.loads(json.dumps(corpus_data))
    broken["facts"][0]["source_passage_ids"] = ["missing-passage"]

    with pytest.raises(ValueError, match="incomplete source evidence"):
        corpus_factory(broken)


def test_store_rejects_fact_linked_to_another_ipo_evidence(corpus_factory, corpus_data):
    broken = json.loads(json.dumps(corpus_data))
    broken["facts"][0]["source_passage_ids"] = ["p-other-ipo"]

    with pytest.raises(ValueError, match="another IPO's evidence"):
        corpus_factory(broken)


def test_store_rejects_summary_with_cross_ipo_evidence(corpus_factory, corpus_data):
    broken = json.loads(json.dumps(corpus_data))
    broken["summaries"][0]["source_passage_ids"] = ["p-other-ipo"]

    with pytest.raises(ValueError, match="another IPO's evidence"):
        corpus_factory(broken)


def test_store_rejects_summary_fact_from_another_ipo(corpus_factory, corpus_data):
    broken = json.loads(json.dumps(corpus_data))
    broken["facts"].append(
        {
            "id": "f-other-ipo",
            "ipo_id": "other-ipo",
            "metric": "revenue",
            "subject": "Other Limited",
            "value": "1",
            "raw_unit": "INR million",
            "currency": "INR",
            "basis": "consolidated",
            "period_end": "2024-03-31",
            "qualifier": "reported",
            "note": "Synthetic test fact.",
            "source_passage_ids": ["p-other-ipo"],
            "review_status": "approved",
        }
    )
    broken["summaries"][0]["fact_ids"] = ["f-other-ipo"]

    with pytest.raises(ValueError, match="another IPO's facts"):
        corpus_factory(broken)
