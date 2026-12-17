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
from bharatipo.provider import ParamClient
from bharatipo.retrieval import AnswerService, SearchUnavailable, _basis, _subject, _year, topic_hint
from bharatipo.store import CorpusStore


class RecordingProvider(ParamClient):
    def __init__(self, settings):
        super().__init__(settings)
        self.last_vector = None
        self.calls = 0

    def embed_one(self, text: str) -> list[float]:
        vector = super().embed_one(text)
        self.last_vector = vector
        self.calls += 1
        return vector


def retrieval_scores(service: AnswerService, provider: RecordingProvider, question: str, ipo_id: str, selected_passage_id: str | None) -> dict:
    if provider.last_vector is None or service.index is None:
        return {}
    ranked = [(p, score) for p, score in service.index.rank(provider.last_vector) if p.get("ipo_id") == ipo_id]
    intent = topic_hint(question)
    subject, year, basis = _subject(question), _year(question), _basis(question)
    if intent:
        ranked = [(p, score) for p, score in ranked if p.get("topic") == intent]
    if subject:
        ranked = [(p, score) for p, score in ranked if subject in p.get("subject", "").casefold() or subject in p.get("text", "").casefold()]
    if year:
        ranked = [(p, score) for p, score in ranked if service._passage_matches_year(p, year)]
    if basis:
        ranked = [(p, score) for p, score in ranked if p.get("basis") in (basis, "not_applicable", None)]
    group_scores = {}
    for passage, score in ranked:
        group = str(passage.get("answer_group", passage["id"]))
        group_scores[group] = max(score, group_scores.get(group, -1.0))
    selected_group = next((p.get("answer_group") for p, _ in ranked if p.get("id") == selected_passage_id), None)
    selected_score = group_scores.get(str(selected_group)) if selected_group is not None else None
    competitor_scores = [score for group, score in group_scores.items() if group != selected_group]
    margin = selected_score - max(competitor_scores) if selected_score is not None and competitor_scores else selected_score
    return {"selected_group_cosine": selected_score, "selected_group_margin": margin, "candidate_group_count": len(group_scores)}


def metrics(rows: list[dict], field: str) -> dict:
    recalls, reciprocal_ranks, hit1 = [], [], []
    for row in rows:
        gold = set(row["gold_passage_ids"])
        result = row[field]
        ranked = result.get("passage_ids", [])
        top3 = ranked[:3]
        recalls.append(len(gold.intersection(top3)) / len(gold) if gold else 0.0)
        hit1.append(bool(ranked and ranked[0] in gold))
        reciprocal_ranks.append(next((1.0 / (i + 1) for i, value in enumerate(ranked) if value in gold), 0.0))
    n = len(rows)
    return {
        "n": n,
        "recall_at_3": round(sum(recalls) / n, 4) if n else None,
        "hit_at_1": round(sum(hit1) / n, 4) if n else None,
        "mrr_at_3": round(sum(reciprocal_ranks) / n, 4) if n else None,
    }


def main() -> int:
    settings = Settings.from_env()
    store = CorpusStore(settings.data_path, settings.db_path, settings.data_path.parent / "manifest.json")
    provider = RecordingProvider(settings)
    service = AnswerService(settings, store, provider)
    if service.index is None or service.index.vectors is None:
        print(json.dumps({"status": "blocked", "reason": "semantic_index_not_ready"}))
        return 2
    query_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "evaluation" / "golden-queries-v1.json"
    if not query_path.is_absolute():
        query_path = ROOT / query_path
    fixture = json.loads(query_path.read_text(encoding="utf-8"))
    if fixture.get("release_id") != store.release_id:
        print(json.dumps({"status": "blocked", "reason": "release_mismatch"}))
        return 2

    rows = []
    start_calls = provider.calls
    for item in fixture["queries"]:
        question = item["question"]
        semantic_start = time.perf_counter()
        try:
            semantic = service.ask(item["ipo_id"] if "ipo_id" in item else "swiggy", AskRequest(question=question, locale=item["locale"], mode="semantic"))
        except SearchUnavailable as exc:
            print(json.dumps({"status": "failed", "query_id": item["id"], "error": exc.code, "calls_so_far": provider.calls - start_calls}, ensure_ascii=False))
            return 1
        semantic_ms = round((time.perf_counter() - semantic_start) * 1000, 1)
        semantic_ids = [entry["passage_id"] for entry in semantic.related_passages]
        scores = retrieval_scores(service, provider, question, "swiggy", semantic_ids[0] if semantic_ids else None)
        citation_ids = {citation.passage_id for citation in semantic.citations}
        valid_passage_ids = {p["id"] for p in store.passages("swiggy")}
        documents = {d["id"]: d for d in store.documents("swiggy")}
        passages = {p["id"]: p for p in store.passages("swiggy")}
        citations_valid = bool(citation_ids) and all(
            cid in valid_passage_ids
            and passages[cid]["document_id"] in documents
            and bool(documents[passages[cid]["document_id"]].get("pdf_url"))
            and bool(passages[cid].get("pdf_page"))
            for cid in citation_ids
        )

        keyword_start = time.perf_counter()
        keyword = service.ask("swiggy", AskRequest(question=question, locale=item["locale"], mode="keyword"))
        keyword_ms = round((time.perf_counter() - keyword_start) * 1000, 1)
        keyword_ids = [entry["passage_id"] for entry in keyword.related_passages]
        rows.append({
            "id": item["id"], "locale": item["locale"], "topic": item["topic"],
            "question": question, "gold_passage_ids": item["gold_passage_ids"],
            "semantic": {"passage_ids": semantic_ids, "outcome": semantic.outcome, "call_count": semantic.call_count,
                         "latency_ms": semantic_ms, "citation_valid": citations_valid, "citation_count": len(citation_ids), **scores},
            "keyword": {"passage_ids": keyword_ids, "outcome": keyword.outcome, "call_count": keyword.call_count,
                        "latency_ms": keyword_ms},
        })

    by_locale = {}
    for locale in ("en", "hi", "hinglish"):
        locale_rows = [row for row in rows if row["locale"] == locale]
        by_locale[locale] = {"semantic": metrics(locale_rows, "semantic"), "keyword": metrics(locale_rows, "keyword")}
    report = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "status": "completed",
        "split": fixture.get("split", "development_pilot"),
        "purpose": fixture.get("purpose", ""),
        "release_id": store.release_id,
        "content_hash": store.content_hash,
        "model": "param2-embedding",
        "provider_host": "api-3cf4b59f.bharatgen.com",
        "query_count": len(rows),
        "semantic_calls": provider.calls - start_calls,
        "languages": ["English", "Hindi", "Hinglish"],
        "overall": {"semantic": metrics(rows, "semantic"), "keyword": metrics(rows, "keyword")},
        "by_locale": by_locale,
        "citation_validity": {
            "valid_responses": sum(bool(row["semantic"].get("citation_valid")) for row in rows),
            "responses_with_citations": sum(bool(row["semantic"].get("citation_count")) for row in rows),
            "note": "Each returned citation is checked against an approved passage, document, official PDF URL, and one-based PDF page."
        },
        "queries": rows,
        "limitations": [
            "Small single-issuer pilot set, not a broad benchmark.",
            "Relevance labels are manually assigned prospectus passage IDs.",
            "Hindi and Hinglish query performance is tested. Those answer summaries are owner-approved in the current release, but retrieval metrics do not evaluate their localized copy quality.",
            "Cosine similarity is a ranking score, not a probability.",
        ],
        "answer_policy": "Semantic responses remain evidence-only until separately calibrated; no answer accuracy is inferred from retrieval metrics.",
    }
    out = ROOT / "evaluation" / f"retrieval-{report['split']}-results.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "completed", "query_count": len(rows), "semantic_calls": report["semantic_calls"], "overall": report["overall"], "by_locale": by_locale, "citation_validity": report["citation_validity"], "output": str(out)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
