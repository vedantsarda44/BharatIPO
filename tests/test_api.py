from __future__ import annotations

from fastapi.testclient import TestClient


class NoNetworkProvider:
    def __init__(self):
        self.calls = []

    def ready(self):
        return True, None

    def embed_one(self, text):
        self.calls.append(text)
        raise AssertionError("keyword API test must not call the provider")


def _create_client(tmp_path, corpus_factory, settings_factory, provider=None):
    from bharatipo.main import create_app

    settings = settings_factory(tmp_path)
    store = corpus_factory(root=tmp_path / "corpus")
    app = create_app(settings=settings, store=store, provider=provider or NoNetworkProvider())
    return TestClient(app), store


def test_health_readiness_is_keyless_and_never_probes_model(tmp_path, corpus_factory, settings_factory):
    provider = NoNetworkProvider()
    client, _ = _create_client(tmp_path, corpus_factory, settings_factory, provider)

    live = client.get("/health/live")
    ready = client.get("/health/ready")

    assert live.status_code == 200
    assert live.json() == {"alive": True}
    assert ready.status_code == 200
    assert ready.json()["reader"] is True
    assert ready.json()["mode"] == "keyword"
    assert ready.json()["semantic"] is False
    assert provider.calls == []
    assert live.headers["x-content-type-options"] == "nosniff"
    assert ready.headers["cache-control"] == "no-store"


def test_ipo_api_returns_reviewed_facts_and_requested_locale_only(tmp_path, corpus_factory, settings_factory):
    client, store = _create_client(tmp_path, corpus_factory, settings_factory)
    response = client.get("/api/ipos/demo-ipo?locale=en")
    payload = response.json()

    assert response.status_code == 200
    assert payload["release_id"] == store.release_id
    assert payload["ipo"]["issuer_status"] == "historical"
    assert [item["id"] for item in payload["facts"]] == ["f-net-proceeds"]
    assert {item["locale"] for item in payload["summaries"]} == {"en"}
    assert {item["locale"] for item in payload["terms"]} <= {"en"}
    assert all(item["review_status"] == "approved" for item in payload["summaries"])


def test_evidence_api_preserves_printed_and_pdf_page_citation(tmp_path, corpus_factory, settings_factory):
    client, _ = _create_client(tmp_path, corpus_factory, settings_factory)
    response = client.get("/api/evidence/p-proceeds")
    payload = response.json()

    assert response.status_code == 200
    assert payload["passage"]["printed_page"] == 142
    assert payload["passage"]["pdf_page"] == 147
    assert payload["document"]["pdf_url"] == "https://example.test/docs/demo.pdf"
    assert payload["passage"]["document_id"] == payload["document"]["id"]


def test_evidence_and_terms_api_do_not_expose_unreviewed_records(tmp_path, corpus_factory, settings_factory):
    client, _ = _create_client(tmp_path, corpus_factory, settings_factory)

    assert client.get("/api/evidence/p-draft").status_code == 404
    assert client.get("/api/terms/net-proceeds-hi?locale=hi").status_code == 404
    assert client.get("/api/terms/net-proceeds?locale=en").json()["term"]["review_status"] == "approved"


def test_keyword_ask_returns_typed_response_and_citation_without_provider_call(
    tmp_path, corpus_factory, settings_factory
):
    provider = NoNetworkProvider()
    client, _ = _create_client(tmp_path, corpus_factory, settings_factory, provider)
    response = client.post(
        "/api/ipos/demo-ipo/ask",
        json={"question": "Where will the money raised go?", "locale": "en", "mode": "keyword"},
    )
    payload = response.json()

    assert response.status_code == 200
    assert payload["outcome"] == "answer"
    assert payload["mode"] == "keyword"
    assert payload["call_count"] == 0
    assert payload["answer"]["kind"] == "direct_fact"
    assert payload["citations"][0]["printed_page"] == "142"
    assert payload["citations"][0]["pdf_page"] == 147
    assert payload["citations"][0]["url"] == "https://example.test/docs/demo.pdf"
    assert provider.calls == []


def test_request_validation_errors_use_contract_shape(tmp_path, corpus_factory, settings_factory):
    client, _ = _create_client(tmp_path, corpus_factory, settings_factory)
    response = client.post(
        "/api/ipos/demo-ipo/ask",
        json={"question": "x" * 401, "locale": "en", "mode": "keyword"},
    )

    assert response.status_code == 422
    assert set(response.json()) == {"error"}
    assert response.json()["error"]["code"] == "invalid_request"
    assert response.json()["error"]["retryable"] is False


def test_not_found_ipo_uses_contract_error_shape(tmp_path, corpus_factory, settings_factory):
    client, _ = _create_client(tmp_path, corpus_factory, settings_factory)
    response = client.get("/api/ipos/not-in-corpus")

    assert response.status_code == 404
    assert set(response.json()) == {"error"}
    assert response.json()["error"]["code"] == "ipo_not_found"
    assert response.json()["error"]["retryable"] is False


def test_invalid_locale_returns_contract_error_shape(tmp_path, corpus_factory, settings_factory):
    client, _ = _create_client(tmp_path, corpus_factory, settings_factory)
    response = client.get("/api/ipos/demo-ipo?locale=ta")

    assert response.status_code == 422
    assert set(response.json()) == {"error"}
    assert response.json()["error"]["code"] == "invalid_locale"

