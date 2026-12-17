from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from .config import Settings
from .provider import HOST, MODEL, ParamClient
from .store import CorpusStore


def build_index(settings: Settings, store: CorpusStore, client: ParamClient | None = None) -> dict:
    passages = store.passages_for_index()
    if not passages:
        raise ValueError("No approved passages are available for indexing")
    client = client or ParamClient(settings)
    vectors: list[list[float]] = []
    # Single-item calls keep the input-to-output mapping unambiguous until batch ordering is verified.
    for passage in passages:
        vectors.append(client.embed_one(passage["text"]))
    widths = {len(vector) for vector in vectors}
    if len(widths) != 1:
        raise ValueError("Embedding dimensions differ within the index")
    matrix = np.asarray(vectors, dtype=np.float32)
    if not np.isfinite(matrix).all():
        raise ValueError("Embedding matrix contains non-finite values")
    norms = np.linalg.norm(matrix, axis=1)
    if np.any(norms <= 0):
        raise ValueError("Embedding matrix contains a zero vector")
    matrix = matrix / norms[:, None]
    metadata = {
        "schema_version": 1,
        "release_id": store.release_id,
        "content_hash": store.content_hash,
        "passage_hash": store.passage_hash,
        "model": MODEL,
        "provider_host": HOST,
        "dimension": int(matrix.shape[1]),
        "passage_ids": [passage["id"] for passage in passages],
        "text_hashes": [passage["text_hash"] for passage in passages],
        "created_at": datetime.now(timezone.utc).isoformat(),
        "calls": len(passages),
    }
    settings.index_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(settings.index_path, vectors=matrix, metadata=np.array(json.dumps(metadata, sort_keys=True)))
    return metadata


class EmbeddingIndex:
    def __init__(self, settings: Settings, store: CorpusStore):
        self.path = Path(settings.index_path)
        self.metadata: dict | None = None
        self.vectors: np.ndarray | None = None
        self.passages: list[dict] = []
        if not self.path.is_file():
            return
        try:
            with np.load(self.path, allow_pickle=False) as archive:
                matrix = np.asarray(archive["vectors"], dtype=np.float32)
                metadata = json.loads(str(archive["metadata"].item()))
        except Exception as exc:
            raise ValueError("Embedding index is unreadable") from exc
        passages = store.passages_for_index()
        expected_ids = [passage["id"] for passage in passages]
        expected_hashes = [passage["text_hash"] for passage in passages]
        if (
            metadata.get("schema_version") != 1
            or metadata.get("release_id") != store.release_id
            or metadata.get("model") != MODEL
            or metadata.get("provider_host") != HOST
            or metadata.get("passage_ids") != expected_ids
            or metadata.get("text_hashes") != expected_hashes
            or (metadata.get("passage_hash") is not None and metadata.get("passage_hash") != store.passage_hash)
        ):
            raise ValueError("Embedding index does not match the current approved passage set")
        if matrix.ndim != 2 or matrix.shape[0] != len(passages) or matrix.shape[1] != metadata.get("dimension"):
            raise ValueError("Embedding index dimensions do not match its manifest")
        if not np.isfinite(matrix).all():
            raise ValueError("Embedding index contains non-finite values")
        norms = np.linalg.norm(matrix, axis=1)
        if np.any(norms <= 0):
            raise ValueError("Embedding index contains a zero vector")
        self.vectors = matrix / norms[:, None]
        self.metadata = metadata
        self.passages = passages

    def rank(self, query_vector: list[float]) -> list[tuple[dict, float]]:
        if self.vectors is None:
            raise ValueError("Embedding index is not ready")
        query = np.asarray(query_vector, dtype=np.float32)
        if query.ndim != 1 or query.shape[0] != self.vectors.shape[1] or not np.isfinite(query).all():
            raise ValueError("Query vector does not match the index")
        norm = float(np.linalg.norm(query))
        if norm <= 0:
            raise ValueError("Query vector has zero norm")
        scores = self.vectors @ (query / norm)
        order = np.argsort(-scores, kind="stable")
        return [(self.passages[int(i)], float(scores[int(i)])) for i in order]
