from __future__ import annotations

import json

import numpy as np
import pytest


def _write_index(settings, store, *, content_hash=None, vectors=None, text_hashes=None):
    from bharatipo.provider import HOST, MODEL

    passages = store.passages_for_index()
    matrix = np.asarray(vectors if vectors is not None else [[0.0, 1.0] for _ in passages], dtype=np.float32)
    metadata = {
        "schema_version": 1,
        "release_id": store.release_id,
        "content_hash": content_hash if content_hash is not None else store.content_hash,
        "passage_hash": store.passage_hash,
        "model": MODEL,
        "provider_host": HOST,
        "dimension": int(matrix.shape[1]),
        "passage_ids": [p["id"] for p in passages],
        "text_hashes": text_hashes if text_hashes is not None else [p["text_hash"] for p in passages],
        "created_at": "2026-12-17T08:00:00Z",
        "calls": len(passages),
    }
    settings.index_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(settings.index_path, vectors=matrix, metadata=np.array(json.dumps(metadata)))


def test_index_loads_only_matching_release_and_ranks_cosine(corpus_factory, settings_factory, tmp_path):
    from bharatipo.indexing import EmbeddingIndex

    store = corpus_factory()
    settings = settings_factory(tmp_path)
    passages = store.passages_for_index()
    rows = []
    for passage in passages:
        if passage["id"] == "p-proceeds":
            rows.append([1.0, 0.0])
        elif passage["id"] == "p-other-ipo":
            rows.append([-1.0, 0.0])
        else:
            rows.append([0.0, 1.0])
    _write_index(settings, store, vectors=rows)

    index = EmbeddingIndex(settings, store)
    ranked = index.rank([2.0, 0.0])

    assert ranked[0][0]["id"] == "p-proceeds"
    assert ranked[0][1] == pytest.approx(1.0)
    assert ranked[-1][0]["id"] == "p-other-ipo"


def test_index_reuses_vectors_when_non_passage_content_hash_changes(corpus_factory, settings_factory, tmp_path):
    from bharatipo.indexing import EmbeddingIndex

    store = corpus_factory()
    settings = settings_factory(tmp_path)
    _write_index(settings, store, content_hash="0" * 64)

    index = EmbeddingIndex(settings, store)
    assert index.vectors is not None


def test_index_rejects_changed_passage_text_hash(corpus_factory, settings_factory, tmp_path):
    from bharatipo.indexing import EmbeddingIndex

    store = corpus_factory()
    settings = settings_factory(tmp_path)
    passages = store.passages_for_index()
    hashes = [p["text_hash"] for p in passages]
    hashes[0] = "0" * 64
    _write_index(settings, store, text_hashes=hashes)

    with pytest.raises(ValueError, match="approved passage set"):
        EmbeddingIndex(settings, store)


def test_index_rejects_non_finite_or_zero_vectors(corpus_factory, settings_factory, tmp_path):
    from bharatipo.indexing import EmbeddingIndex

    store = corpus_factory()
    settings = settings_factory(tmp_path)
    _write_index(settings, store, vectors=[[0.0, 0.0] for _ in store.passages_for_index()])
    with pytest.raises(ValueError, match="zero vector"):
        EmbeddingIndex(settings, store)

    _write_index(settings, store, vectors=[[float("nan"), 1.0] for _ in store.passages_for_index()])
    with pytest.raises(ValueError, match="non-finite"):
        EmbeddingIndex(settings, store)
