from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bharatipo.config import Settings
from bharatipo.models import AskRequest
from bharatipo.retrieval import AnswerService, SearchUnavailable
from bharatipo.store import CorpusStore


def main() -> int:
    settings = Settings.from_env()
    store = CorpusStore(settings.data_path, settings.db_path, settings.data_path.parent / "manifest.json")
    service = AnswerService(settings, store)
    fixture = json.loads((ROOT / "evaluation" / "negative-queries-v1.json").read_text(encoding="utf-8"))
    if fixture.get("release_id") != store.release_id:
        print(json.dumps({"status": "blocked", "reason": "release_mismatch"}))
        return 2
    rows = []
    for item in fixture["queries"]:
        started = time.perf_counter()
        try:
            response = service.ask("swiggy", AskRequest(question=item["question"], locale=item["locale"], mode="semantic"))
            outcome, reason, calls = response.outcome, response.reason, response.call_count
            citations = len(response.citations)
        except SearchUnavailable as exc:
            outcome, reason, calls, citations = "error", exc.code, 0, 0
        actual_non_answer = outcome not in {"answer", "localized_explanation"}
        rows.append({
            "id": item["id"], "locale": item["locale"], "question": item["question"],
            "expected_outcome": item["expected_outcome"], "outcome": outcome, "reason": reason,
            "expected_call_count": item["expected_call_count"], "call_count": calls,
            "latency_ms": round((time.perf_counter() - started) * 1000, 1),
            "citation_count": citations, "non_answer": actual_non_answer,
            "pass": outcome == item["expected_outcome"] and calls == item["expected_call_count"] and actual_non_answer,
        })
    report = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "status": "completed" if all(row["pass"] for row in rows) else "failed",
        "release_id": store.release_id,
        "model": "param2-embedding",
        "control_count": len(rows),
        "semantic_calls": sum(row["call_count"] for row in rows),
        "non_answer_count": sum(row["non_answer"] for row in rows),
        "pass_count": sum(row["pass"] for row in rows),
        "controls": rows,
        "limitations": ["Five controls are a small guardrail check, not a broad abstention benchmark.", "Related evidence is not treated as an answer; unsupported topic responses contain no direct answer text."],
    }
    out = ROOT / "evaluation" / "negative-results-v1.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("status", "control_count", "semantic_calls", "non_answer_count", "pass_count")}, ensure_ascii=False, indent=2))
    for row in rows:
        print(json.dumps({key: row[key] for key in ("id", "outcome", "call_count", "pass")}, ensure_ascii=False))
    return 0 if report["status"] == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
