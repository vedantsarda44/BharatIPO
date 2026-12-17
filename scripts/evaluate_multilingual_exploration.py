from __future__ import annotations

import json
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bharatipo.config import Settings
from bharatipo.models import AskRequest
from bharatipo.provider import ParamClient, ProviderFailure
from bharatipo.retrieval import AnswerService, SearchUnavailable
from bharatipo.store import CorpusStore


class RecordingProvider(ParamClient):
    def __init__(self, settings):
        super().__init__(settings)
        self.http_requests = 0
        self.successes = 0
        self.failures: list[dict] = []

    def embed_one(self, text: str) -> list[float]:
        self.http_requests += 1
        try:
            vector = super().embed_one(text)
        except ProviderFailure as exc:
            self.failures.append({"error_code": exc.code, "http_status": exc.status})
            raise
        self.successes += 1
        return vector


def metric(rows: list[dict], lane: str) -> dict:
    recalls: list[float] = []
    hit1: list[bool] = []
    reciprocal_ranks: list[float] = []
    for row in rows:
        gold = set(row["gold_passage_ids"])
        ranked = row[lane]["passage_ids"][:3]
        recalls.append(len(gold.intersection(ranked)) / len(gold) if gold else 0.0)
        hit1.append(bool(ranked and ranked[0] in gold))
        reciprocal_ranks.append(next((1.0 / (index + 1) for index, value in enumerate(ranked) if value in gold), 0.0))
    count = len(rows)
    return {
        "n": count,
        "recall_at_3": round(sum(recalls) / count, 4) if count else None,
        "hit_at_1": round(sum(hit1) / count, 4) if count else None,
        "mrr_at_3": round(sum(reciprocal_ranks) / count, 4) if count else None,
    }


def main() -> int:
    settings = Settings.from_env()
    store = CorpusStore(settings.data_path, settings.db_path, settings.data_path.parent / "manifest.json")
    provider = RecordingProvider(settings)
    service = AnswerService(settings, store, provider)
    if service.index is None or service.index.vectors is None:
        print(json.dumps({"status": "blocked", "reason": "semantic_index_not_ready"}))
        return 2

    fixture_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "evaluation" / "multilingual-exploration-v1.json"
    if not fixture_path.is_absolute():
        fixture_path = ROOT / fixture_path
    fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
    if fixture.get("release_id") != store.release_id:
        print(json.dumps({"status": "blocked", "reason": "release_mismatch"}))
        return 2

    documents = {doc["id"]: doc for doc in store.documents("swiggy")}
    passages = {passage["id"]: passage for passage in store.passages("swiggy")}
    rows: list[dict] = []
    started_calls = provider.http_requests
    for item in fixture["queries"]:
        semantic_started = time.perf_counter()
        try:
            # These languages are retrieval probes only. English is the selected answer
            # locale because only English summaries have been approved for the release.
            semantic = service.ask("swiggy", AskRequest(question=item["question"], locale="en", mode="semantic"))
        except SearchUnavailable as exc:
            print(json.dumps({
                "status": "failed",
                "query_id": item["id"],
                "error": exc.code,
                "calls_so_far": provider.http_requests - started_calls,
                "provider_failures": provider.failures,
            }, ensure_ascii=False))
            return 1
        semantic_ms = round((time.perf_counter() - semantic_started) * 1000, 1)
        semantic_ids = [entry["passage_id"] for entry in semantic.related_passages]
        citation_ids = {citation.passage_id for citation in semantic.citations}
        citations_valid = bool(citation_ids) and all(
            cid in passages
            and passages[cid]["document_id"] in documents
            and bool(documents[passages[cid]["document_id"]].get("pdf_url"))
            and bool(passages[cid].get("pdf_page"))
            for cid in citation_ids
        )

        keyword_started = time.perf_counter()
        keyword = service.ask("swiggy", AskRequest(question=item["question"], locale="en", mode="keyword"))
        keyword_ms = round((time.perf_counter() - keyword_started) * 1000, 1)
        rows.append({
            "id": item["id"],
            "query_language": item["language"],
            "topic": item["topic"],
            "question": item["question"],
            "response_locale": fixture["response_locale"],
            "gold_passage_ids": item["gold_passage_ids"],
            "semantic": {
                "passage_ids": semantic_ids,
                "outcome": semantic.outcome,
                "answer_text": semantic.answer.text if semantic.answer else None,
                "call_count": semantic.call_count,
                "latency_ms": semantic_ms,
                "citation_valid": citations_valid,
                "citation_ids": sorted(citation_ids),
            },
            "keyword": {
                "passage_ids": [entry["passage_id"] for entry in keyword.related_passages],
                "outcome": keyword.outcome,
                "answer_text": keyword.answer.text if keyword.answer else None,
                "call_count": keyword.call_count,
                "latency_ms": keyword_ms,
            },
        })

    by_language: dict[str, dict] = {}
    for language in sorted({row["query_language"] for row in rows}):
        language_rows = [row for row in rows if row["query_language"] == language]
        by_language[language] = {
            "semantic": metric(language_rows, "semantic"),
            "keyword": metric(language_rows, "keyword"),
        }
    language_counts = {language: sum(row["query_language"] == language for row in rows) for language in by_language}
    sample_sizes = set(language_counts.values())
    sample_note = f"Small, exploratory, single-issuer sample with {min(sample_sizes)} to {max(sample_sizes)} questions per language."
    limitations = [
        sample_note,
        "Question wording and relevance labels have not been reviewed by native speakers.",
        "This tests retrieval of English prospectus evidence from four additional query languages. It does not establish localized answer-copy support.",
        "The response locale is English because these four query locales have no approved localized summaries. Hindi and Hinglish copy is owner-approved in the current release.",
        "Relevance labels identify prospectus passage IDs; they do not measure factual answer quality.",
    ]
    if fixture.get("tuning_status") == "used":
        limitations.append("This set informed deterministic topic-matching changes. Its results are development evidence, not a held-out estimate.")
    else:
        limitations.append("This set was not used to change retrieval rules or thresholds during the recorded run.")
    report = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "status": "completed",
        "split": fixture["split"],
        "purpose": fixture["purpose"],
        "release_id": store.release_id,
        "content_hash": store.content_hash,
        "model": "param2-embedding",
        "provider_host": "api-3cf4b59f.bharatgen.com",
        "query_count": len(rows),
        "semantic_calls": provider.http_requests - started_calls,
        "provider_successes": provider.successes,
        "provider_failures": provider.failures,
        "languages": list(by_language),
        "overall": {"semantic": metric(rows, "semantic"), "keyword": metric(rows, "keyword")},
        "by_language": by_language,
        "citation_validity": {
            "valid_responses": sum(bool(row["semantic"]["citation_valid"]) for row in rows),
            "responses_with_citations": sum(bool(row["semantic"]["citation_ids"]) for row in rows),
        },
        "queries": rows,
        "limitations": limitations,
    }
    output = ROOT / "evaluation" / f"{fixture_path.stem}-results.json"
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": report["status"],
        "query_count": report["query_count"],
        "semantic_calls": report["semantic_calls"],
        "overall": report["overall"],
        "by_language": by_language,
        "citation_validity": report["citation_validity"],
        "output": str(output),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
