"""One authorized smoke request: English source, Hindi query, Hindi control."""

from __future__ import annotations

import json
import math
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "evaluation" / "provider-diagnostic.json"
ENDPOINT_HOST = "api-3cf4b59f.bharatgen.com"
MODEL = "param2-embedding"
USER_AGENT = "BharatIPO/1.0 (Param API client)"
TEXTS = [
    "The issuer proposed to use fresh issue proceeds to repay some borrowings of its material subsidiary, expand dark stores, invest in technology and cloud infrastructure, promote its platform, and fund acquisitions and general corporate purposes.",
    "आईपीओ से मिलने वाली रकम का कंपनी क्या उपयोग करेगी?",
    "बारिश का मौसम गर्मी के बाद कब आता है?",
]


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001
        return None


def _result(status: str, **fields: object) -> dict[str, object]:
    value = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "status": status,
        "model": MODEL,
        "endpoint_host": ENDPOINT_HOST,
        "calls": 0,
        **fields,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(value, ensure_ascii=False, indent=2))
    return value


def main() -> int:
    load_dotenv(ROOT / ".env", override=False)
    api_key = os.getenv("BHARATGEN_API_KEY", "").strip()
    base = os.getenv("BHARATGEN_BASE_URL", "").strip().rstrip("/")
    model = os.getenv("BHARATGEN_MODEL", "").strip()
    if not api_key:
        _result("blocked", reason="missing_key")
        return 2
    parsed = urlparse(base)
    if parsed.scheme != "https" or parsed.hostname != ENDPOINT_HOST or parsed.path:
        _result("blocked", reason="endpoint_mismatch")
        return 2
    if model != MODEL:
        _result("blocked", reason="model_mismatch")
        return 2

    body = json.dumps({"model": MODEL, "input": TEXTS}, ensure_ascii=False).encode("utf-8")
    req = Request(
        f"https://{ENDPOINT_HOST}/v1/embeddings",
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        },
        method="POST",
    )
    started = time.perf_counter()
    try:
        with build_opener(NoRedirect).open(req, timeout=10) as response:
            status_code = response.status
            raw = response.read(12_000_000)
    except HTTPError as exc:
        elapsed = round((time.perf_counter() - started) * 1000, 1)
        # Persist only whitelisted Cloudflare metadata, never the response body or headers.
        metadata: dict[str, object] = {}
        try:
            upstream = json.loads(exc.read(50_000).decode("utf-8"))
            if isinstance(upstream, dict):
                if isinstance(upstream.get("error_code"), int):
                    metadata["upstream_error_code"] = upstream["error_code"]
                if isinstance(upstream.get("error_name"), str):
                    metadata["upstream_error_name"] = upstream["error_name"][:100]
        except (UnicodeDecodeError, json.JSONDecodeError):
            pass
        _result("failed", calls=1, http_status=exc.code, latency_ms=elapsed, reason="http_error", **metadata)
        return 1
    except (TimeoutError, URLError, OSError) as exc:
        elapsed = round((time.perf_counter() - started) * 1000, 1)
        _result("failed", calls=1, latency_ms=elapsed, reason=type(exc).__name__)
        return 1

    elapsed = round((time.perf_counter() - started) * 1000, 1)
    try:
        payload = json.loads(raw.decode("utf-8"))
        items = payload["data"]
        if status_code != 200 or not isinstance(items, list) or len(items) != len(TEXTS):
            raise ValueError("unexpected_response_shape")
        if not all(isinstance(item, dict) and isinstance(item.get("embedding"), list) for item in items):
            raise ValueError("missing_embedding_array")
        if any("index" in item for item in items):
            if sorted(item.get("index") for item in items) != list(range(len(TEXTS))):
                raise ValueError("invalid_response_indices")
            items = sorted(items, key=lambda item: item["index"])
            mapping = "provider_index"
        else:
            # The portal guarantees one vector per input. Record if positional mapping is all it exposes.
            mapping = "response_position"
        vectors = [[float(x) for x in item["embedding"]] for item in items]
        dims = {len(v) for v in vectors}
        if len(dims) != 1 or not next(iter(dims)):
            raise ValueError("inconsistent_dimensions")
        if any(not math.isfinite(x) for v in vectors for x in v):
            raise ValueError("non_finite_vector")
        norms = [math.sqrt(sum(x * x for x in v)) for v in vectors]
        if any(n <= 0 for n in norms):
            raise ValueError("zero_norm_vector")
        unit = [[x / norm for x in v] for v, norm in zip(vectors, norms, strict=True)]
        sim_related = sum(a * b for a, b in zip(unit[0], unit[1], strict=True))
        sim_control = sum(a * b for a, b in zip(unit[0], unit[2], strict=True))
        _result(
            "connected",
            calls=1,
            http_status=status_code,
            latency_ms=elapsed,
            input_count=len(TEXTS),
            dimensions=len(vectors[0]),
            mapping=mapping,
            related_hindi_cosine=round(sim_related, 6),
            unrelated_control_cosine=round(sim_control, 6),
            smoke_ordering_pass=sim_related > sim_control,
            quality_note="Three-input wiring smoke test only; not an evaluation benchmark.",
        )
        return 0
    except (UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError, ValueError, OverflowError):
        _result(
            "connected_unvalidated",
            calls=1,
            http_status=status_code,
            latency_ms=elapsed,
            reason="unrecognized_response_shape",
            quality_note="A response arrived, but no retrieval quality is claimed.",
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
