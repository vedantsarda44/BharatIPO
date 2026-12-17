from __future__ import annotations

import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest


# Keep test imports away from the developer's local .env and database.
os.environ["PYTHON_DOTENV_DISABLED"] = "1"
_test_runtime = tempfile.TemporaryDirectory(prefix="bharatipo-tests-")
_runtime_root = Path(_test_runtime.name)
os.environ.setdefault("BHARATIPO_DATA_PATH", str(_runtime_root / "content.json"))
os.environ.setdefault("BHARATIPO_DB_PATH", str(_runtime_root / "default.sqlite3"))
os.environ.setdefault("BHARATIPO_INDEX_PATH", str(_runtime_root / "default-index.npz"))

_source = Path(__file__).resolve().parents[1] / "src"
if not _source.is_dir() and os.environ.get("BHARATIPO_SOURCE"):
    _source = Path(os.environ["BHARATIPO_SOURCE"])
if _source.is_dir():
    sys.path.insert(0, str(_source))


@pytest.fixture
def settings_factory():
    from bharatipo.config import Settings

    def make_settings(root: Path) -> Settings:
        return Settings(
            data_path=root / "content.json",
            db_path=root / "bharatipo.sqlite3",
            index_path=root / "param2-index.npz",
            api_key="test-key-never-sent",
            base_url="https://api-3cf4b59f.bharatgen.com",
            model="param2-embedding",
            cutoff=datetime.now(timezone.utc) + timedelta(hours=4),
        )

    return make_settings


@pytest.fixture
def corpus_data() -> dict:
    return {
        "schema_version": 1,
        "release_id": "test-release-1",
        "updated_at": "2026-12-17T08:00:00Z",
        "ipos": [
            {
                "id": "demo-ipo",
                "name": "Demo Limited",
                "issuer_status": "historical",
                "coverage": ["use_of_proceeds", "debt"],
                "document_ids": ["demo-rhp", "alt-rhp"],
            },
            {
                "id": "other-ipo",
                "name": "Other Limited",
                "issuer_status": "historical",
                "coverage": ["business"],
                "document_ids": ["other-rhp"],
            },
        ],
        "documents": [
            {
                "id": "demo-rhp",
                "ipo_id": "demo-ipo",
                "type": "RHP",
                "date": "2024-11-11",
                "title": "Demo Limited Red Herring Prospectus",
                "listing_url": "https://example.test/listing/demo",
                "pdf_url": "https://example.test/docs/demo.pdf",
                "page_count": 541,
                "sha256": "a" * 64,
            },
            {
                "id": "alt-rhp",
                "ipo_id": "demo-ipo",
                "type": "Annual report",
                "date": "2024-09-30",
                "title": "Demo Limited Annual Report",
                "listing_url": "https://example.test/listing/demo-ar",
                "pdf_url": "https://example.test/docs/demo-ar.pdf",
                "page_count": 80,
                "sha256": "b" * 64,
            },
            {
                "id": "other-rhp",
                "ipo_id": "other-ipo",
                "type": "RHP",
                "date": "2024-09-01",
                "title": "Other Limited RHP",
                "listing_url": "https://example.test/listing/other",
                "pdf_url": "https://example.test/docs/other.pdf",
                "page_count": 120,
                "sha256": "c" * 64,
            },
        ],
        "passages": [
            {
                "id": "p-proceeds",
                "ipo_id": "demo-ipo",
                "document_id": "demo-rhp",
                "section": "Objects of the Offer",
                "printed_page": 142,
                "pdf_page": 147,
                "language": "en",
                "topic": "use_of_proceeds",
                "answer_group": "proceeds-main",
                "subject": "Demo Limited",
                "basis": "not_applicable",
                "period_end": "2024-09-30",
                "text": "Fresh issue proceeds will fund repayment, expansion, technology, marketing and general corporate purposes.",
                "review_status": "approved",
            },
            {
                "id": "p-debt",
                "ipo_id": "demo-ipo",
                "document_id": "alt-rhp",
                "section": "Borrowings",
                "printed_page": 392,
                "pdf_page": 397,
                "language": "en",
                "topic": "debt",
                "answer_group": "debt-consolidated-2024",
                "subject": "Demo Limited Group",
                "basis": "consolidated",
                "period_end": "2024-09-30",
                "text": "Consolidated outstanding borrowings were INR 2584.31 million as of September 30 2024.",
                "review_status": "approved",
            },
            {
                "id": "p-draft",
                "ipo_id": "demo-ipo",
                "document_id": "demo-rhp",
                "section": "Objects of the Offer",
                "printed_page": 143,
                "pdf_page": 148,
                "language": "en",
                "topic": "use_of_proceeds",
                "answer_group": "proceeds-draft",
                "subject": "Demo Limited",
                "basis": "not_applicable",
                "period_end": "2024-09-30",
                "text": "Draft-only unsupported use of proceeds copy.",
                "review_status": "draft",
            },
            {
                "id": "p-other-ipo",
                "ipo_id": "other-ipo",
                "document_id": "other-rhp",
                "section": "Business",
                "printed_page": 22,
                "pdf_page": 22,
                "language": "en",
                "topic": "business",
                "answer_group": "other-business",
                "subject": "Other Limited",
                "basis": "not_applicable",
                "period_end": None,
                "text": "Other Limited provides logistics services.",
                "review_status": "approved",
            },
        ],
        "facts": [
            {
                "id": "f-net-proceeds",
                "ipo_id": "demo-ipo",
                "metric": "estimated_net_fresh_issue_proceeds",
                "subject": "Demo Limited",
                "value": "43589.82",
                "raw_unit": "INR million",
                "currency": "INR",
                "basis": "not_applicable",
                "period_end": "2024-09-30",
                "qualifier": "estimated",
                "note": "Source records amounts in INR million.",
                "topics": ["use_of_proceeds"],
                "source_passage_ids": ["p-proceeds"],
                "review_status": "approved",
            },
            {
                "id": "f-draft",
                "ipo_id": "demo-ipo",
                "metric": "unreviewed_amount",
                "subject": "Demo Limited",
                "value": "999",
                "raw_unit": "INR million",
                "currency": "INR",
                "basis": "not_applicable",
                "period_end": "2024-09-30",
                "qualifier": "draft",
                "note": "Must remain hidden.",
                "topics": ["use_of_proceeds"],
                "source_passage_ids": ["p-proceeds"],
                "review_status": "draft",
            },
        ],
        "summaries": [
            {
                "ipo_id": "demo-ipo",
                "locale": "en",
                "topic": "use_of_proceeds",
                "text": "The offer document says net fresh-issue proceeds are intended for the listed purposes.",
                "review_status": "approved",
                "source_passage_ids": ["p-proceeds"],
                "fact_ids": ["f-net-proceeds"],
            },
            {
                "ipo_id": "demo-ipo",
                "locale": "hi",
                "topic": "use_of_proceeds",
                "text": "Unreviewed Hindi explanation must remain hidden.",
                "review_status": "draft",
                "source_passage_ids": ["p-proceeds"],
                "fact_ids": ["f-net-proceeds"],
            },
            {
                "ipo_id": "demo-ipo",
                "locale": "en",
                "topic": "debt",
                "text": "The filing states the period-end consolidated borrowing amount.",
                "review_status": "approved",
                "source_passage_ids": ["p-debt"],
                "fact_ids": [],
            },
        ],
        "terms": [
            {
                "id": "net-proceeds",
                "locale": "en",
                "label": "Net proceeds",
                "definition": "Proceeds after issue expenses.",
                "example": "Illustrative example.",
                "topic": "use_of_proceeds",
                "review_status": "approved",
                "source_passage_ids": ["p-proceeds"],
            },
            {
                "id": "net-proceeds-hi",
                "locale": "hi",
                "label": "Hindi draft term",
                "definition": "Must remain hidden.",
                "example": "",
                "topic": "use_of_proceeds",
                "review_status": "draft",
                "source_passage_ids": ["p-proceeds"],
            },
        ],
    }


@pytest.fixture
def corpus_factory(tmp_path, corpus_data):
    from bharatipo.store import CorpusStore

    def make_store(data: dict | None = None, root: Path | None = None) -> CorpusStore:
        target = root or tmp_path
        target.mkdir(parents=True, exist_ok=True)
        data_path = target / "content.json"
        data_path.write_text(__import__("json").dumps(data or corpus_data, ensure_ascii=False), encoding="utf-8")
        return CorpusStore(data_path, target / "corpus.sqlite3", target / "manifest.json")

    return make_store
