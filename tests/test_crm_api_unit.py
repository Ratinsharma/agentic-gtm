"""Unit tests for CRM REST API paths (workflows.crm_sync) — no real network calls.

All httpx traffic goes through httpx.MockTransport; async tests run via
asyncio.run() (repo pattern — no pytest-asyncio dependency).
"""
import asyncio
import json
from pathlib import Path

import httpx
import pytest

from workflows.crm_sync import CRMConfigError, HubSpotSync, SalesforceSync

SF_ENV_VARS = [
    "SALESFORCE_INSTANCE_URL",
    "SALESFORCE_CLIENT_ID",
    "SALESFORCE_CLIENT_SECRET",
    "SALESFORCE_USERNAME",
    "SALESFORCE_PASSWORD",
    "SALESFORCE_TOKEN",
    "SALESFORCE_API_VERSION",
    "SALESFORCE_JWT_PRIVATE_KEY",
]


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    """Guarantee no real .env credentials leak into these tests."""
    for var in SF_ENV_VARS + ["HUBSPOT_API_KEY"]:
        monkeypatch.delenv(var, raising=False)


def _sf(tmp_path, handler, **creds) -> SalesforceSync:
    return SalesforceSync(
        export_dir=str(tmp_path),
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        **creds,
    )


def _hs(tmp_path, handler, **kwargs) -> HubSpotSync:
    return HubSpotSync(
        export_dir=str(tmp_path),
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        **kwargs,
    )


def _sf_full_creds() -> dict:
    return {
        "instance_url": "https://myorg.example.my.salesforce.com",
        "client_id": "cid",
        "client_secret": "secret",
        "username": "user@example.com",
        "password": "pw",
        "security_token": "tok",
    }


def _token_response() -> httpx.Response:
    return httpx.Response(
        200,
        json={"access_token": "tok123", "instance_url": "https://x.example"},
    )


# ── Salesforce: config errors ────────────────────────────────────────────────


def test_salesforce_missing_creds_raises(tmp_path):
    sync = SalesforceSync(export_dir=str(tmp_path))

    async def run():
        await sync.authenticate()

    with pytest.raises(CRMConfigError) as excinfo:
        asyncio.run(run())
    msg = str(excinfo.value)
    assert "SALESFORCE_INSTANCE_URL" in msg
    assert "SALESFORCE_CLIENT_ID" in msg
    assert "SALESFORCE_PASSWORD" in msg
    assert "SALESFORCE_TOKEN" in msg


def test_salesforce_api_ops_require_auth(tmp_path):
    sync = SalesforceSync(export_dir=str(tmp_path), **_sf_full_creds())

    async def run():
        await sync.query("SELECT Id FROM Account")

    with pytest.raises(CRMConfigError, match="authenticate"):
        asyncio.run(run())


# ── Salesforce: OAuth2 password grant ────────────────────────────────────────


def test_salesforce_auth_password_flow(tmp_path):
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["body"] = request.content.decode()
        return _token_response()

    sync = _sf(tmp_path, handler, **_sf_full_creds())
    asyncio.run(sync.authenticate())
    assert sync.access_token == "tok123"
    assert "/services/oauth2/token" in seen["url"]
    assert "grant_type=password" in seen["body"]
    assert "pwtok" in seen["body"]  # password + security token
    asyncio.run(sync.close())


# ── Salesforce: upsert + SOQL query ──────────────────────────────────────────


def test_salesforce_upsert_and_query(tmp_path):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        path = request.url.path
        if path.endswith("/services/oauth2/token"):
            return _token_response()
        if request.method == "PATCH":
            return httpx.Response(204)
        if request.method == "GET":
            return httpx.Response(
                200,
                json={"records": [{"Id": "001xx", "Name": "Acme"}], "totalSize": 1, "done": True},
            )
        return httpx.Response(405)

    sync = _sf(tmp_path, handler, **_sf_full_creds())
    asyncio.run(sync.authenticate())

    result = asyncio.run(
        sync.upsert_record(
            "Account", "External_Id__c", "Acme", {"Name": "Acme", "Phone": "555"}
        )
    )
    assert result["success"] is True
    patch_calls = [c for c in calls if c.method == "PATCH"]
    assert len(patch_calls) == 1
    assert patch_calls[0].url.path == "/services/data/59.0/sobjects/Account/External_Id__c/Acme"
    assert patch_calls[0].headers["Authorization"] == "Bearer tok123"

    records = asyncio.run(sync.query("SELECT Id, Name FROM Account"))
    assert records == [{"Id": "001xx", "Name": "Acme"}]
    get_calls = [c for c in calls if c.method == "GET"]
    assert get_calls[0].url.params["q"] == "SELECT Id, Name FROM Account"
    asyncio.run(sync.close())


def test_salesforce_sync_api_mode(tmp_path):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/services/oauth2/token"):
            return _token_response()
        if request.method == "PATCH":
            return httpx.Response(204)
        return httpx.Response(404)

    sync = _sf(tmp_path, handler, **_sf_full_creds())
    result = asyncio.run(
        sync.sync_opportunities([{"company": "Acme", "stage": "negotiation", "amount": 5000}])
    )
    assert result["mode"] == "api"
    assert result["records"][0]["success"] is True
    asyncio.run(sync.close())


def test_salesforce_sync_falls_back_to_csv_on_api_error(tmp_path):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/services/oauth2/token"):
            return _token_response()
        return httpx.Response(500, json={"error": "boom"})

    sync = _sf(tmp_path, handler, **_sf_full_creds())
    result = asyncio.run(
        sync.sync_opportunities([{"company": "Acme", "stage": "negotiation"}])
    )
    assert result["mode"] == "csv"
    text = Path(result["path"]).read_text()
    assert "Negotiation/Review" in text  # stage map preserved
    assert "Acme" in text


def test_salesforce_sync_falls_back_to_csv_when_creds_missing(tmp_path):
    sync = SalesforceSync(export_dir=str(tmp_path))
    result = asyncio.run(
        sync.sync_opportunities([{"company": "Acme", "stage": "negotiation"}])
    )
    assert result["mode"] == "csv"
    assert "Negotiation/Review" in Path(result["path"]).read_text()


# ── HubSpot: config errors ───────────────────────────────────────────────────


def test_hubspot_missing_token_raises(tmp_path):
    sync = HubSpotSync(export_dir=str(tmp_path))

    async def run():
        await sync.create_object("companies", {"name": "Acme"})

    with pytest.raises(CRMConfigError, match="HUBSPOT_API_KEY"):
        asyncio.run(run())


# ── HubSpot: search + create + update ────────────────────────────────────────


def test_hubspot_search_then_update(tmp_path):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        path = request.url.path
        if path.endswith("/objects/contacts/search"):
            return httpx.Response(
                200, json={"results": [{"id": "777", "properties": {"email": "a@b.com"}}]}
            )
        if request.method == "PATCH" and path.endswith("/objects/contacts/777"):
            return httpx.Response(
                200, json={"id": "777", "properties": {"lifecyclestage": "opportunity"}}
            )
        return httpx.Response(404)

    sync = _hs(tmp_path, handler, api_key="hub-123")
    result = asyncio.run(
        sync.upsert_contact({"email": "a@b.com", "lifecyclestage": "opportunity"})
    )
    assert result["created"] is False
    patch_calls = [c for c in calls if c.method == "PATCH"]
    assert len(patch_calls) == 1
    body = json.loads(patch_calls[0].content.decode())
    assert body["properties"]["lifecyclestage"] == "opportunity"
    assert patch_calls[0].headers["Authorization"] == "Bearer hub-123"
    asyncio.run(sync.close())


def test_hubspot_creates_when_no_search_hit(tmp_path):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        path = request.url.path
        if path.endswith("/objects/companies/search"):
            return httpx.Response(200, json={"results": []})
        if request.method == "POST" and path.endswith("/objects/companies"):
            return httpx.Response(201, json={"id": "888", "properties": {"domain": "acme.com"}})
        return httpx.Response(404)

    sync = _hs(tmp_path, handler, api_key="hub-123")
    result = asyncio.run(
        sync.upsert_company_by_domain({"name": "Acme", "domain": "acme.com"}, "acme.com")
    )
    assert result["created"] is True
    assert result["id"] == "888"
    post_calls = [c for c in calls if c.method == "POST" and c.url.path.endswith("/objects/companies")]
    assert len(post_calls) == 1
    assert json.loads(post_calls[0].content.decode())["properties"]["domain"] == "acme.com"
    asyncio.run(sync.close())


def test_hubspot_push_contacts_maps_lifecycle(tmp_path):
    captured = []

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/search"):
            return httpx.Response(200, json={"results": []})
        if request.method == "POST" and path.endswith("/objects/companies"):
            return httpx.Response(201, json={"id": "888"})
        if request.method == "POST" and path.endswith("/objects/contacts"):
            captured.append(json.loads(request.content.decode()))
            return httpx.Response(201, json={"id": "999"})
        return httpx.Response(404)

    sync = _hs(tmp_path, handler, api_key="hub-123")
    asyncio.run(
        sync.push_contacts(
            [{"company": "Acme", "contact": "Jane Doe", "email": "jane@acme.com", "stage": "closed_lost"}]
        )
    )
    props = captured[0]["properties"]
    assert props["lifecyclestage"] == "other"  # API mapping (lowercase HubSpot values)
    assert props["firstname"] == "Jane"
    assert props["lastname"] == "Doe"


def test_hubspot_sync_falls_back_to_csv_when_creds_missing(tmp_path):
    sync = HubSpotSync(export_dir=str(tmp_path))
    result = asyncio.run(
        sync.sync_contacts([{"company": "Acme", "contact": "Jane Doe", "stage": "closed_lost"}])
    )
    assert result["mode"] == "csv"
    text = Path(result["path"]).read_text()
    assert "Other" in text  # lifecycle map preserved
    assert "Jane" in text


# ── Mapping invariants ───────────────────────────────────────────────────────


def test_lifecycle_api_mapping_covers_all_stages():
    for stage in HubSpotSync.LIFECYCLE_MAPPING:
        assert stage in HubSpotSync.LIFECYCLE_API_MAPPING


def test_stage_mapping_unchanged():
    assert SalesforceSync.STAGE_MAPPING["negotiation"] == "Negotiation/Review"
    assert SalesforceSync.STAGE_MAPPING["closed_lost"] == "Closed Lost"
    assert SalesforceSync.STAGE_MAPPING["closed_won"] == "Closed Won"
