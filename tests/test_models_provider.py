from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError


def test_ask_request_normalizes_unicode_and_bounds_history():
    from bharatipo.models import AskRequest

    request = AskRequest(
        question="  cafe\u0301   funds raised  ",
        locale="hi",
        mode="keyword",
        history=[{"question": f"q{i}", "topic": "business", "evidence_ids": []} for i in range(4)],
    )
    assert request.question == "café funds raised"
    assert len(request.history) == 4


@pytest.mark.parametrize(
    "payload",
    [
        {"question": "   "},
        {"question": "!?"},
        {"question": "x" * 401},
        {"question": "what?", "mode": "generation"},
        {"question": "what?", "locale": "ta"},
        {"question": "what?", "extra": "must be rejected"},
        {"question": "what?", "history": [{"question": "x", "topic": "a", "evidence_ids": []}] * 5},
    ],
)
def test_ask_request_rejects_invalid_fields(payload):
    from bharatipo.models import AskRequest

    with pytest.raises(ValidationError):
        AskRequest.model_validate(payload)


def test_param_client_sends_fixed_request_and_descriptive_user_agent(monkeypatch, tmp_path, settings_factory):
    import bharatipo.provider as provider_module
    from bharatipo.provider import ParamClient

    settings = settings_factory(tmp_path)
    captured = {}

    class Response:
        status_code = 200

        @staticmethod
        def json():
            return {"data": [{"embedding": [3.0, 4.0]}]}

    class Client:
        def __init__(self, **kwargs):
            captured["client_options"] = kwargs

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def post(self, url, *, headers, json):
            captured["url"] = url
            captured["headers"] = headers
            captured["payload"] = json
            return Response()

    monkeypatch.setattr(provider_module.httpx, "Client", Client)
    vector = ParamClient(settings).embed_one("Hindi query")

    assert captured["url"] == "https://api-3cf4b59f.bharatgen.com/v1/embeddings"
    assert captured["payload"] == {"model": "param2-embedding", "input": "Hindi query"}
    assert captured["headers"]["Authorization"] == "Bearer test-key-never-sent"
    assert captured["headers"]["User-Agent"].startswith("BharatIPO/")
    assert captured["client_options"]["follow_redirects"] is False
    assert vector == pytest.approx([0.6, 0.8])


def test_param_client_rejects_redirects_and_does_not_retry(monkeypatch, tmp_path, settings_factory):
    import bharatipo.provider as provider_module
    from bharatipo.provider import ParamClient, ProviderFailure

    settings = settings_factory(tmp_path)
    calls = []

    class Response:
        status_code = 403

    class Client:
        def __init__(self, **kwargs):
            assert kwargs["follow_redirects"] is False

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def post(self, *_args, **_kwargs):
            calls.append(1)
            return Response()

    monkeypatch.setattr(provider_module.httpx, "Client", Client)
    with pytest.raises(ProviderFailure) as error:
        ParamClient(settings).embed_one("query")

    assert error.value.status == 403
    assert error.value.code == "provider_authentication_rejected"
    assert error.value.calls == 1
    assert calls == [1]
    assert "test-key-never-sent" not in str(error.value)


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"data": []},
        {"data": [{"embedding": []}]},
        {"data": [{"embedding": [0.0, 0.0]}]},
        {"data": [{"embedding": [float("nan"), 1.0]}]},
        {"data": [{"embedding": ["not-a-number"]}]},
        {"data": [{"embedding": [1.0], "index": 1}]},
        {"data": [{"embedding": [1.0]}, {"embedding": [0.0]}]},
    ],
)
def test_param_client_rejects_malformed_or_unsafe_embedding_response(
    monkeypatch, tmp_path, settings_factory, payload
):
    import bharatipo.provider as provider_module
    from bharatipo.provider import ParamClient, ProviderFailure

    class Response:
        status_code = 200

        @staticmethod
        def json():
            return payload

    class Client:
        def __init__(self, **_kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def post(self, *_args, **_kwargs):
            return Response()

    monkeypatch.setattr(provider_module.httpx, "Client", Client)
    with pytest.raises(ProviderFailure) as error:
        ParamClient(settings_factory(tmp_path)).embed_one("query")

    assert error.value.code == "provider_response_unvalidated"
    assert error.value.status == 200


@pytest.mark.parametrize("status,expected_code", [(401, "provider_authentication_rejected"), (429, "provider_rate_limited")])
def test_param_client_classifies_auth_and_rate_limit_responses(
    monkeypatch, tmp_path, settings_factory, status, expected_code
):
    import bharatipo.provider as provider_module
    from bharatipo.provider import ParamClient, ProviderFailure

    class Response:
        status_code = status

    class Client:
        def __init__(self, **_kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def post(self, *_args, **_kwargs):
            return Response()

    monkeypatch.setattr(provider_module.httpx, "Client", Client)
    with pytest.raises(ProviderFailure) as error:
        ParamClient(settings_factory(tmp_path)).embed_one("query")

    assert error.value.code == expected_code
    assert error.value.status == status


@pytest.mark.parametrize(
    "field,value,expected",
    [
        ("base_url", "http://api-3cf4b59f.bharatgen.com", "endpoint_not_verified"),
        ("base_url", "https://other.example.test", "endpoint_not_verified"),
        ("model", "param2-embedded", "model_not_verified"),
        ("api_key", "", "key_not_configured"),
    ],
)
def test_provider_readiness_fails_closed(field, value, expected, tmp_path, settings_factory):
    from dataclasses import replace

    from bharatipo.provider import ParamClient

    settings = settings_factory(tmp_path)
    client = ParamClient(replace(settings, **{field: value}))
    assert client.ready() == (False, expected)


def test_provider_readiness_expires_at_configured_cutoff(tmp_path, settings_factory):
    from dataclasses import replace

    from bharatipo.provider import ParamClient

    settings = settings_factory(tmp_path)
    expired = replace(settings, cutoff=datetime.now(timezone.utc) - timedelta(seconds=1))
    assert ParamClient(expired).ready() == (False, "event_access_window_ended")


def test_provider_readiness_does_not_assume_expiry_when_cutoff_is_unknown(tmp_path, settings_factory):
    from dataclasses import replace

    from bharatipo.provider import ParamClient

    settings = settings_factory(tmp_path)
    unbounded = replace(settings, cutoff=None)
    assert ParamClient(unbounded).ready() == (True, None)
