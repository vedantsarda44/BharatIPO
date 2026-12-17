from __future__ import annotations

import math
from datetime import datetime, timezone
from urllib.parse import urlparse

import httpx

from .config import Settings


HOST = "api-3cf4b59f.bharatgen.com"
MODEL = "param2-embedding"
USER_AGENT = "BharatIPO/1.0 (Param API client)"


class ProviderFailure(RuntimeError):
    def __init__(self, code: str, status: int | None = None):
        super().__init__(code)
        self.code = code
        self.status = status
        self.calls = 1


class ParamClient:
    """Minimal documented event API client. It never retries or follows redirects."""

    def __init__(self, settings: Settings):
        self.settings = settings

    def ready(self) -> tuple[bool, str | None]:
        parsed = urlparse(self.settings.base_url)
        if parsed.scheme != "https" or parsed.hostname != HOST or parsed.path:
            return False, "endpoint_not_verified"
        if self.settings.model != MODEL:
            return False, "model_not_verified"
        if not self.settings.api_key:
            return False, "key_not_configured"
        if self.settings.cutoff is not None and datetime.now(timezone.utc) >= self.settings.cutoff.astimezone(timezone.utc):
            return False, "event_access_window_ended"
        return True, None

    def embed_one(self, text: str) -> list[float]:
        enabled, reason = self.ready()
        if not enabled:
            raise ProviderFailure(reason or "provider_unavailable", 403 if reason == "event_access_window_ended" else None)
        if not text or not text.strip():
            raise ProviderFailure("empty_input")
        try:
            with httpx.Client(timeout=httpx.Timeout(10.0, connect=3.0), follow_redirects=False) as client:
                response = client.post(
                    f"https://{HOST}/v1/embeddings",
                    headers={
                        "Authorization": f"Bearer {self.settings.api_key}",
                        "Accept": "application/json",
                        "User-Agent": USER_AGENT,
                    },
                    json={"model": MODEL, "input": text},
                )
        except httpx.TimeoutException:
            raise ProviderFailure("provider_timeout") from None
        except httpx.HTTPError:
            raise ProviderFailure("provider_transport_error") from None
        if response.status_code != 200:
            if response.status_code in (401, 403):
                code = "provider_authentication_rejected"
            elif response.status_code == 429:
                code = "provider_rate_limited"
            else:
                code = "provider_http_error"
            raise ProviderFailure(code, response.status_code)
        try:
            payload = response.json()
            data = payload["data"]
            if not isinstance(data, list) or len(data) != 1:
                raise ValueError
            record = data[0]
            if not isinstance(record, dict) or not isinstance(record.get("embedding"), list):
                raise ValueError
            if "index" in record and record["index"] != 0:
                raise ValueError
            vector = [float(value) for value in record["embedding"]]
            if not vector or any(not math.isfinite(value) for value in vector):
                raise ValueError
            norm = math.sqrt(sum(value * value for value in vector))
            if not math.isfinite(norm) or norm <= 0:
                raise ValueError
            return [value / norm for value in vector]
        except (ValueError, TypeError, KeyError, OverflowError):
            raise ProviderFailure("provider_response_unvalidated", response.status_code) from None
