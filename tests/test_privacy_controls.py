import asyncio
import logging

import httpx
import pytest

from workflows.crm_sync import SalesforceSync, _parse_json


def _sync(tmp_path, handler):
    return SalesforceSync(
        export_dir=str(tmp_path),
        instance_url="https://example.my.salesforce.com",
        client_id="client-id",
        client_secret="client-secret",
        username="user@example.com",
        password="password",
        security_token="token",
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )


def test_invalid_provider_json_does_not_echo_response_body():
    response = httpx.Response(
        200,
        text="provider-body-sensitive-content",
        request=httpx.Request("GET", "https://provider.example"),
    )

    with pytest.raises(RuntimeError) as excinfo:
        _parse_json(response)

    assert "HTTP 200" in str(excinfo.value)
    assert "provider-body-sensitive-content" not in str(excinfo.value)


def test_crm_failure_logs_status_without_payloads_auth_or_email(tmp_path, caplog):
    provider_body = "provider-body-objection-secret"
    contact_email = "person@example.com"
    record_body = "full deal and objection body"

    def handler(request):
        assert request.headers["Authorization"] == "Bearer access-token"
        return httpx.Response(
            400,
            json={"error": provider_body},
            request=request,
        )

    sync = _sync(tmp_path, handler)
    sync.access_token = "access-token"
    caplog.set_level(logging.DEBUG)

    async def run():
        await sync.upsert_record(
            "Opportunity",
            "External_Id__c",
            "external-1",
            {
                "Name": "Acme",
                "Description": record_body,
                "ContactEmail__c": contact_email,
            },
        )

    with pytest.raises(httpx.HTTPStatusError):
        asyncio.run(run())

    assert "status_code=400" in caplog.text
    assert "HTTPStatusError" in caplog.text
    assert provider_body not in caplog.text
    assert contact_email not in caplog.text
    assert record_body not in caplog.text
    assert "access-token" not in caplog.text
    assert "Authorization" not in caplog.text
    asyncio.run(sync.close())


def test_safe_logging_helper_never_serializes_exception_text(caplog):
    from orchestrator.security.logging import log_safe_exception

    error = RuntimeError("request body, prompt, email@example.com, Authorization")
    caplog.set_level(logging.ERROR)

    log_safe_exception(
        logging.getLogger("tests.safe_logging"), logging.ERROR, "crm.sync_failed", error
    )

    assert "error_type=RuntimeError" in caplog.text
    assert "request body" not in caplog.text
    assert "email@example.com" not in caplog.text
    assert "Authorization" not in caplog.text
