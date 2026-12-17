from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any


EMPTY = {
    "schema_version": 1,
    "release_id": "initial-empty",
    "updated_at": None,
    "ipos": [],
    "documents": [],
    "passages": [],
    "facts": [],
    "summaries": [],
    "terms": [],
}


def canonical_hash(value: dict[str, Any]) -> str:
    canonical = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


class CorpusStore:
    """Small, content-hash checked SQLite snapshot of the approved corpus."""

    def __init__(self, data_path: Path, db_path: Path, manifest_path: Path | None = None):
        self.data_path = Path(data_path)
        self.db_path = Path(db_path)
        self.manifest_path = manifest_path or self.data_path.parent / "manifest.json"
        if self.data_path.exists():
            self.data = json.loads(self.data_path.read_text(encoding="utf-8"))
        else:
            self.data = dict(EMPTY)
        self._validate()
        self.release_id = str(self.data.get("release_id", "unknown"))
        self.content_hash = canonical_hash(self.data)
        if self.manifest_path.exists():
            manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
            expected = manifest.get("content_sha256")
            if expected and expected != self.content_hash:
                raise ValueError("content manifest hash mismatch")
            release = manifest.get("release_id")
            if release and release not in {"initial-empty", self.release_id}:
                raise ValueError("content manifest release mismatch")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._seed_if_needed()

    @property
    def passage_hash(self) -> str:
        """Fingerprint the ordered approved passage IDs and text hashes.

        Embedding vectors depend on passage text and model configuration, not
        on summaries, labels, or other corpus metadata.
        """
        passages = self.passages_for_index()
        return canonical_hash(
            {
                "release_id": self.release_id,
                "passages": [
                    {"id": passage["id"], "text_hash": passage["text_hash"]}
                    for passage in passages
                ],
            }
        )

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path, timeout=3)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA busy_timeout=3000")
        return connection

    @contextmanager
    def _connection(self):
        db = self.connect()
        try:
            with db:
                yield db
        finally:
            db.close()

    def _validate(self) -> None:
        required = {"schema_version", "release_id", "ipos", "documents", "passages", "facts", "summaries", "terms"}
        if not isinstance(self.data, dict) or not required.issubset(self.data):
            raise ValueError("content.json does not match the v1 corpus contract")
        if self.data.get("schema_version") != 1:
            raise ValueError("unsupported corpus schema version")
        for key in ("ipos", "documents", "passages", "facts", "summaries", "terms"):
            if not isinstance(self.data.get(key), list):
                raise ValueError(f"{key} must be a list")
        ipo_ids = self._unique(self.data["ipos"], "id", "ipos")
        doc_ids = self._unique(self.data["documents"], "id", "documents")
        passage_ids = self._unique(self.data["passages"], "id", "passages")
        fact_ids = self._unique(self.data["facts"], "id", "facts")
        term_keys = [(term.get("id"), term.get("locale")) for term in self.data["terms"]]
        if any(not isinstance(key, str) or not key for pair in term_keys for key in pair) or len(set(term_keys)) != len(term_keys):
            raise ValueError("terms must have unique non-empty id and locale pairs")
        docs_by_id = {item["id"]: item for item in self.data["documents"]}
        passages_by_id = {item["id"]: item for item in self.data["passages"]}
        facts_by_id = {item["id"]: item for item in self.data["facts"]}
        for ipo in self.data["ipos"]:
            references = ipo.get("document_ids", [])
            if not set(references).issubset(doc_ids):
                raise ValueError(f"IPO {ipo['id']} references an unknown document")
            if any(docs_by_id[doc_id].get("ipo_id") != ipo["id"] for doc_id in references):
                raise ValueError(f"IPO {ipo['id']} references another IPO's document")
        for doc in self.data["documents"]:
            if doc.get("ipo_id") not in ipo_ids:
                raise ValueError(f"document {doc.get('id')} references unknown IPO")
        for passage in self.data["passages"]:
            if passage.get("ipo_id") not in ipo_ids or passage.get("document_id") not in doc_ids:
                raise ValueError(f"passage {passage.get('id')} has an invalid source reference")
            doc = next(d for d in self.data["documents"] if d["id"] == passage["document_id"])
            if doc.get("ipo_id") != passage.get("ipo_id"):
                raise ValueError(f"passage {passage.get('id')} crosses IPO scope")
            for page_field in ("pdf_page",):
                page = passage.get(page_field)
                if page is not None and (not isinstance(page, int) or page < 1):
                    raise ValueError(f"passage {passage.get('id')} has an invalid PDF page")
        for fact in self.data["facts"]:
            if fact.get("ipo_id") not in ipo_ids:
                raise ValueError(f"fact {fact.get('id')} references unknown IPO")
            source_ids = fact.get("source_passage_ids", [])
            if not source_ids or not set(source_ids).issubset(passage_ids):
                raise ValueError(f"fact {fact.get('id')} has incomplete source evidence")
            if any(passages_by_id[source_id].get("ipo_id") != fact["ipo_id"] for source_id in source_ids):
                raise ValueError(f"fact {fact.get('id')} cites another IPO's evidence")
        for item in self.data["summaries"]:
            if item.get("ipo_id") not in ipo_ids:
                raise ValueError("summary references unknown IPO")
            if not set(item.get("source_passage_ids", [])).issubset(passage_ids):
                raise ValueError("summary has invalid source passages")
            if any(passages_by_id[source_id].get("ipo_id") != item["ipo_id"] for source_id in item.get("source_passage_ids", [])):
                raise ValueError("summary cites another IPO's evidence")
            if not set(item.get("fact_ids", [])).issubset(fact_ids):
                raise ValueError("summary has invalid fact references")
            if any(facts_by_id[fact_id].get("ipo_id") != item["ipo_id"] for fact_id in item.get("fact_ids", [])):
                raise ValueError("summary references another IPO's facts")
        for term in self.data["terms"]:
            source_ids = term.get("source_passage_ids", [])
            if not set(source_ids).issubset(passage_ids):
                raise ValueError(f"term {term.get('id')} has invalid source passages")

    @staticmethod
    def _unique(items: list[dict[str, Any]], field: str, label: str) -> set[str]:
        values = [item.get(field) for item in items]
        if any(not isinstance(value, str) or not value for value in values) or len(set(values)) != len(values):
            raise ValueError(f"{label} must have unique non-empty {field} values")
        return set(values)

    def _seed_if_needed(self) -> None:
        with self._connection() as db:
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS ipos (id TEXT PRIMARY KEY, payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS documents (id TEXT PRIMARY KEY, ipo_id TEXT NOT NULL, payload TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS idx_documents_ipo ON documents(ipo_id);
                CREATE TABLE IF NOT EXISTS passages (
                    id TEXT PRIMARY KEY, ipo_id TEXT NOT NULL, document_id TEXT NOT NULL,
                    topic TEXT NOT NULL, answer_group TEXT NOT NULL, subject TEXT NOT NULL,
                    basis TEXT, period_end TEXT, text TEXT NOT NULL, text_hash TEXT NOT NULL,
                    review_status TEXT NOT NULL, payload TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_passages_ipo_review ON passages(ipo_id, review_status);
                CREATE TABLE IF NOT EXISTS facts (
                    id TEXT PRIMARY KEY, ipo_id TEXT NOT NULL, metric TEXT NOT NULL, subject TEXT NOT NULL,
                    value TEXT, raw_unit TEXT, currency TEXT, basis TEXT, period_end TEXT,
                    qualifier TEXT NOT NULL, note TEXT, source_ids TEXT NOT NULL,
                    review_status TEXT NOT NULL, payload TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_facts_ipo_metric ON facts(ipo_id, metric, review_status);
                CREATE TABLE IF NOT EXISTS summaries (
                    ipo_id TEXT NOT NULL, locale TEXT NOT NULL, topic TEXT NOT NULL,
                    review_status TEXT NOT NULL, payload TEXT NOT NULL,
                    PRIMARY KEY (ipo_id, locale, topic)
                );
                CREATE TABLE IF NOT EXISTS terms (
                    id TEXT NOT NULL, locale TEXT NOT NULL, review_status TEXT NOT NULL,
                    payload TEXT NOT NULL, PRIMARY KEY (id, locale)
                );
                """
            )
            row = db.execute("SELECT value FROM metadata WHERE key='content_hash'").fetchone()
            if row and row[0] == self.content_hash:
                return
            for table in ("terms", "summaries", "facts", "passages", "documents", "ipos"):
                db.execute(f"DELETE FROM {table}")
            db.execute("DELETE FROM metadata")
            for ipo in self.data["ipos"]:
                db.execute("INSERT INTO ipos VALUES (?,?)", (ipo["id"], _json(ipo)))
            passage_hashes: dict[str, str] = {}
            for passage in self.data["passages"]:
                normalized = " ".join(str(passage.get("text", "")).split())
                if not normalized:
                    raise ValueError(f"passage {passage['id']} has no searchable text")
                text_hash = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
                passage_hashes[passage["id"]] = text_hash
            for document in self.data["documents"]:
                db.execute("INSERT INTO documents VALUES (?,?,?)", (document["id"], document["ipo_id"], _json(document)))
            for passage in self.data["passages"]:
                normalized = " ".join(str(passage.get("text", "")).split())
                db.execute(
                    "INSERT INTO passages VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        passage["id"], passage["ipo_id"], passage["document_id"], passage.get("topic", ""),
                        passage.get("answer_group", ""), passage.get("subject", ""), passage.get("basis"),
                        passage.get("period_end"), normalized, passage_hashes[passage["id"]],
                        passage.get("review_status", "draft"), _json(passage),
                    ),
                )
            for fact in self.data["facts"]:
                db.execute(
                    "INSERT INTO facts VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        fact["id"], fact["ipo_id"], fact["metric"], fact["subject"], fact.get("value"),
                        fact.get("raw_unit"), fact.get("currency"), fact.get("basis"), fact.get("period_end"),
                        fact.get("qualifier", ""), fact.get("note"), _json(fact.get("source_passage_ids", [])),
                        fact.get("review_status", "draft"), _json(fact),
                    ),
                )
            for summary in self.data["summaries"]:
                db.execute(
                    "INSERT INTO summaries VALUES (?,?,?,?,?)",
                    (summary["ipo_id"], summary["locale"], summary["topic"], summary.get("review_status", "draft"), _json(summary)),
                )
            for term in self.data["terms"]:
                db.execute(
                    "INSERT INTO terms VALUES (?,?,?,?)",
                    (term["id"], term["locale"], term.get("review_status", "draft"), _json(term)),
                )
            db.execute("INSERT INTO metadata VALUES ('content_hash',?)", (self.content_hash,))
            db.execute("INSERT INTO metadata VALUES ('release_id',?)", (self.release_id,))

    def _rows(self, sql: str, args: tuple = ()) -> list[dict[str, Any]]:
        with self._connection() as db:
            return [json.loads(row[0]) for row in db.execute(sql, args)]

    def ipos(self) -> list[dict[str, Any]]:
        return self._rows("SELECT payload FROM ipos ORDER BY id")

    def ipo(self, ipo_id: str) -> dict[str, Any] | None:
        rows = self._rows("SELECT payload FROM ipos WHERE id=?", (ipo_id,))
        return rows[0] if rows else None

    def documents(self, ipo_id: str) -> list[dict[str, Any]]:
        rows = self._rows("SELECT payload FROM documents WHERE ipo_id=?", (ipo_id,))
        return sorted(rows, key=lambda document: str(document.get("date") or ""), reverse=True)

    def passages(self, ipo_id: str, approved_only: bool = True) -> list[dict[str, Any]]:
        query = "SELECT payload FROM passages WHERE ipo_id=?"
        if approved_only:
            query += " AND review_status='approved'"
        query += " ORDER BY id"
        return self._rows(query, (ipo_id,))

    def passages_for_index(self) -> list[dict[str, Any]]:
        """Passages have already been corpus-validated and contain their current text hashes."""
        with self._connection() as db:
            rows = db.execute(
                "SELECT payload, text_hash FROM passages WHERE review_status='approved' ORDER BY id"
            ).fetchall()
        result = []
        for row in rows:
            passage = json.loads(row[0])
            passage["text_hash"] = row[1]
            result.append(passage)
        return result

    def passage(self, passage_id: str) -> dict[str, Any] | None:
        rows = self._rows("SELECT payload FROM passages WHERE id=? AND review_status='approved'", (passage_id,))
        return rows[0] if rows else None

    def facts(self, ipo_id: str, fact_ids: list[str] | None = None) -> list[dict[str, Any]]:
        if fact_ids is not None:
            if not fact_ids:
                return []
            marks = ",".join("?" for _ in fact_ids)
            sql = f"SELECT payload FROM facts WHERE ipo_id=? AND review_status='approved' AND id IN ({marks})"
            return self._rows(sql, (ipo_id, *fact_ids))
        return self._rows("SELECT payload FROM facts WHERE ipo_id=? AND review_status='approved'", (ipo_id,))

    def summaries(self, ipo_id: str, locale: str | None = None) -> list[dict[str, Any]]:
        if locale:
            return self._rows(
                "SELECT payload FROM summaries WHERE ipo_id=? AND locale=? AND review_status='approved' ORDER BY topic",
                (ipo_id, locale),
            )
        return self._rows("SELECT payload FROM summaries WHERE ipo_id=? AND review_status='approved' ORDER BY locale,topic", (ipo_id,))

    def summary(self, ipo_id: str, locale: str, topic: str) -> dict[str, Any] | None:
        rows = self._rows(
            "SELECT payload FROM summaries WHERE ipo_id=? AND locale=? AND topic=? AND review_status='approved'",
            (ipo_id, locale, topic),
        )
        return rows[0] if rows else None

    def terms(self, locale: str | None = None) -> list[dict[str, Any]]:
        if locale:
            return self._rows("SELECT payload FROM terms WHERE locale=? AND review_status='approved' ORDER BY id", (locale,))
        return self._rows("SELECT payload FROM terms WHERE review_status='approved' ORDER BY id,locale")

    def term(self, term_id: str, locale: str) -> dict[str, Any] | None:
        rows = self._rows("SELECT payload FROM terms WHERE id=? AND locale=? AND review_status='approved'", (term_id, locale))
        return rows[0] if rows else None
