from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bharatipo.config import Settings
from bharatipo.indexing import EmbeddingIndex, build_index
from bharatipo.provider import ParamClient
from bharatipo.store import CorpusStore


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a Param 2 index for approved evidence passages.")
    parser.add_argument("--force", action="store_true", help="rebuild even when a matching index already exists")
    args = parser.parse_args()

    settings = Settings.from_env()
    store = CorpusStore(settings.data_path, settings.db_path, settings.data_path.parent / "manifest.json")
    if not args.force:
        try:
            existing = EmbeddingIndex(settings, store)
        except (OSError, ValueError):
            existing = None
        if existing is not None and existing.vectors is not None and existing.metadata is not None:
            print(json.dumps({
                "status": "reused",
                "release_id": existing.metadata["release_id"],
                "content_hash": existing.metadata["content_hash"],
                "model": existing.metadata["model"],
                "dimension": existing.metadata["dimension"],
                "passage_count": len(existing.metadata["passage_ids"]),
                "calls": 0,
            }, indent=2))
            return 0

    provider = ParamClient(settings)
    ready, reason = provider.ready()
    if not ready:
        print(json.dumps({"status": "blocked", "reason": reason, "calls": 0}))
        return 2
    try:
        metadata = build_index(settings, store, provider)
    except Exception as exc:
        # Do not expose provider response bodies, credentials, or request text.
        print(json.dumps({"status": "failed", "error_type": type(exc).__name__}))
        return 1
    print(json.dumps({"status": "indexed", **metadata}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
