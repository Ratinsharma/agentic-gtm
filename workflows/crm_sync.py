"""CRM integration workflows — real REST API sync with offline CSV fallback.

Two integration targets:

- ``SalesforceSync`` — Salesforce REST API: OAuth2 username-password or JWT
  bearer auth, SObject upserts via external ID
  (``PATCH /services/data/vXX.X/sobjects/Account/External_Id__c/{id}``), SOQL
  queries (``GET /services/data/vXX.X/query?q=...``).
- ``HubSpotSync`` — HubSpot CRM v3 with a private-app token:
  ``POST /crm/v3/objects/companies|contacts``, search + update.

Both classes keep their original CSV export methods as an explicit offline
fallback: when API credentials are missing (or an API call fails), the
``sync_*`` helpers log a warning and write the same CSV exports as before.

Credentials are read from the environment (see ``.env.example``):
SALESFORCE_INSTANCE_URL, SALESFORCE_CLIENT_ID, SALESFORCE_CLIENT_SECRET,
SALESFORCE_USERNAME, SALESFORCE_PASSWORD, SALESFORCE_TOKEN and HUBSPOT_API_KEY.
"""
import csv
import logging
import os
import time
from datetime import date, datetime
from pathlib import Path
from urllib.parse import quote

import httpx
from dotenv import load_dotenv

from orchestrator.security.csv_safe import sanitize_csv_row
from orchestrator.security.logging import log_safe_event, log_safe_exception

load_dotenv()

logger = logging.getLogger(__name__)


class CRMConfigError(Exception):
    """Raised when CRM API credentials are missing or misconfigured."""


def _parse_json(resp: httpx.Response) -> dict:
    """Parse a JSON API response; tolerate 204 / empty bodies.

    Mirrors the invalid-JSON handling in orchestrator/models.py.
    """
    if resp.status_code == 204 or not resp.content:
        return {}
    try:
        return resp.json()
    except ValueError as e:
        raise RuntimeError(
            f"Invalid CRM response body (HTTP {resp.status_code})"
        ) from e


def _deal_amount(deal: dict) -> int | float:
    value = deal["value"] if "value" in deal else deal.get("amount", 0)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 0
    return value or 0


def _deal_close_date(deal: dict) -> str:
    value = deal.get("close_date")
    if value is None:
        return date.today().isoformat()
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return date.fromisoformat(str(value)).isoformat()


def _deal_external_id(deal: dict) -> tuple[str, str]:
    for field in ("external_id", "id", "company"):
        value = str(deal.get(field) or "").strip()
        if value:
            return value, field
    return "", "missing"


class SalesforceSync:
    """Salesforce CRM integration — REST API with offline CSV fallback."""

    SALESFORCE_FIELDS = [
        "Id", "Name", "AccountId", "OwnerId", "StageName",
        "Amount", "CloseDate", "LeadSource", "Description"
    ]

    STAGE_MAPPING = {
        "identified": "Open - Not Contacted",
        "researched": "Working - Contacted",
        "connected": "Working - Contacted",
        "messaged": "Working - Contacted",
        "replied": "Qualified",
        "call_booked": "Qualified",
        "call_completed": "Qualification",
        "opportunity": "Needs Analysis",
        "proposal": "Proposal/Price Quote",
        "negotiation": "Negotiation/Review",
        "closed_won": "Closed Won",
        "closed_lost": "Closed Lost",
    }

    def __init__(
        self,
        export_dir: str = "data/crm",
        instance_url: str | None = None,
        client_id: str | None = None,
        client_secret: str | None = None,
        username: str | None = None,
        password: str | None = None,
        security_token: str | None = None,
        jwt_private_key: str | None = None,
        client: httpx.AsyncClient | None = None,
    ):
        self.export_dir = Path(export_dir)
        self.export_dir.mkdir(parents=True, exist_ok=True)
        self.instance_url = (
            instance_url or os.environ.get("SALESFORCE_INSTANCE_URL", "")
        ).rstrip("/")
        self.client_id = client_id or os.environ.get("SALESFORCE_CLIENT_ID")
        self.client_secret = client_secret or os.environ.get("SALESFORCE_CLIENT_SECRET")
        self.username = username or os.environ.get("SALESFORCE_USERNAME")
        self.password = password or os.environ.get("SALESFORCE_PASSWORD")
        self.security_token = security_token or os.environ.get("SALESFORCE_TOKEN")
        self.jwt_private_key = jwt_private_key or os.environ.get(
            "SALESFORCE_JWT_PRIVATE_KEY"
        )
        self.api_version = os.environ.get(
            "SALESFORCE_API_VERSION", "59.0"
        ).strip().lstrip("v")
        self.access_token: str | None = None
        self._client = client

    # ── Auth (REST API) ─────────────────────────────────────────────────────

    def _require_creds(self) -> None:
        """Raise CRMConfigError naming every missing env var."""
        missing = [
            name
            for name, value in (
                ("SALESFORCE_INSTANCE_URL", self.instance_url),
                ("SALESFORCE_CLIENT_ID", self.client_id),
                ("SALESFORCE_CLIENT_SECRET", self.client_secret),
                ("SALESFORCE_USERNAME", self.username),
                ("SALESFORCE_PASSWORD", self.password),
                ("SALESFORCE_TOKEN", self.security_token),
            )
            if not value
        ]
        if missing:
            raise CRMConfigError(
                "Missing Salesforce API credentials: set the "
                + ", ".join(missing)
                + " environment variable(s) (see .env.example)"
            )

    def _require_client(self) -> httpx.AsyncClient:
        if self._client is None:
            raise CRMConfigError("Salesforce HTTP client is not initialized")
        return self._client

    async def authenticate(self) -> None:
        """Authenticate against Salesforce OAuth2 and cache the access token.

        Uses the username-password grant by default; switches to the JWT
        bearer flow when SALESFORCE_JWT_PRIVATE_KEY (or the jwt_private_key
        init arg) is configured.
        """
        self._require_creds()
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=30.0)
        if self.jwt_private_key:
            await self._authenticate_jwt()
        else:
            await self._authenticate_password()

    async def _authenticate_password(self) -> None:
        client = self._require_client()
        url = f"{self.instance_url}/services/oauth2/token"
        data = {
            "grant_type": "password",
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "username": self.username,
            "password": f"{self.password}{self.security_token}",
        }
        try:
            resp = await client.post(url, data=data)
            resp.raise_for_status()
        except httpx.HTTPStatusError as e:
            log_safe_exception(
                logger, logging.ERROR, "salesforce.oauth_password_failed", e
            )
            raise CRMConfigError(
                f"Salesforce authentication failed (HTTP {e.response.status_code}): "
                "check the SALESFORCE_* environment variables"
            ) from e
        except httpx.HTTPError as e:
            log_safe_exception(logger, logging.ERROR, "salesforce.oauth_password_network", e)
            raise
        await self._consume_token_response(resp)

    async def _authenticate_jwt(self) -> None:
        if not self.jwt_private_key:
            raise CRMConfigError("Salesforce JWT private key is not configured")
        try:
            import jwt
        except ImportError as e:
            raise CRMConfigError(
                "JWT bearer auth requires PyJWT (pip install 'pyjwt[crypto]'); "
                "or unset SALESFORCE_JWT_PRIVATE_KEY to use the password grant"
            ) from e
        client = self._require_client()
        url = f"{self.instance_url}/services/oauth2/token"
        assertion = jwt.encode(
            {
                "iss": self.client_id,
                "sub": self.username,
                "aud": url,
                "exp": int(time.time()) + 300,
            },
            self.jwt_private_key,
            algorithm="RS256",
        )
        try:
            resp = await client.post(
                url,
                data={
                    "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                    "assertion": assertion,
                },
            )
            resp.raise_for_status()
        except httpx.HTTPStatusError as e:
            log_safe_exception(
                logger, logging.ERROR, "salesforce.oauth_jwt_failed", e
            )
            raise CRMConfigError(
                f"Salesforce authentication failed (HTTP {e.response.status_code}): "
                "check the SALESFORCE_* environment variables and cert config"
            ) from e
        except httpx.HTTPError as e:
            log_safe_exception(logger, logging.ERROR, "salesforce.oauth_jwt_network", e)
            raise

        await self._consume_token_response(resp)

    async def _consume_token_response(self, resp: httpx.Response) -> None:
        token_data = _parse_json(resp)
        self.access_token = token_data.get("access_token")
        if not self.access_token:
            raise CRMConfigError(
                "Salesforce OAuth2 response did not include access_token"
            )
        token_instance = token_data.get("instance_url")
        if token_instance:
            self.instance_url = token_instance.rstrip("/")
        log_safe_event(
            logger, logging.INFO, "salesforce.authenticated", status_code=resp.status_code
        )

    def _auth_headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
        }

    # ── REST API operations ─────────────────────────────────────────────────

    async def query(self, soql: str) -> list:
        """Run a SOQL query: GET /services/data/vXX.X/query?q=..."""
        self._require_creds()
        if self.access_token is None:
            raise CRMConfigError(
                "Not authenticated: call `await authenticate()` first"
            )
        client = self._require_client()
        url = f"{self.instance_url}/services/data/{self.api_version}/query"
        try:
            resp = await client.get(
                url, params={"q": soql}, headers=self._auth_headers()
            )
            resp.raise_for_status()
        except httpx.HTTPStatusError as e:
            log_safe_exception(logger, logging.ERROR, "salesforce.query_failed", e)
            raise
        except httpx.HTTPError as e:
            log_safe_exception(logger, logging.ERROR, "salesforce.query_network", e)
            raise
        return _parse_json(resp).get("records", [])

    async def upsert_record(
        self,
        sobject: str,
        external_id_field: str,
        external_id: str,
        payload: dict,
    ) -> dict:
        """Upsert an SObject via external ID:
        PATCH /services/data/vXX.X/sobjects/{sobject}/{external_id_field}/{id}
        """
        self._require_creds()
        if self.access_token is None:
            raise CRMConfigError(
                "Not authenticated: call `await authenticate()` first"
            )
        client = self._require_client()
        url = (
            f"{self.instance_url}/services/data/{self.api_version}"
            f"/sobjects/{sobject}/{external_id_field}/{quote(external_id, safe='')}"
        )
        try:
            resp = await client.patch(
                url, json=payload, headers=self._auth_headers()
            )
            resp.raise_for_status()
        except httpx.HTTPStatusError as e:
            log_safe_exception(logger, logging.ERROR, "salesforce.upsert_failed", e)
            raise
        except httpx.HTTPError as e:
            log_safe_exception(logger, logging.ERROR, "salesforce.upsert_network", e)
            raise
        log_safe_event(
            logger, logging.INFO, "salesforce.upserted", status_code=resp.status_code
        )
        return {"success": True, "status_code": resp.status_code, **_parse_json(resp)}

    def _account_payload(self, deal: dict) -> dict:
        return {
            "Name": deal.get("company", ""),
            "Phone": deal.get("phone", ""),
            "Description": deal.get("notes", ""),
        }

    def _opportunity_payload(self, deal: dict) -> dict:
        return {
            "Name": deal.get("company", ""),
            "StageName": self.STAGE_MAPPING.get(
                deal.get("stage", "identified"), "Open - Not Contacted"
            ),
            "Amount": _deal_amount(deal),
            "CloseDate": _deal_close_date(deal),
            "LeadSource": "AI Swarm",
            "Description": deal.get("notes", ""),
        }

    async def push_accounts(
        self, deals: list, external_id_field: str = "External_Id__c"
    ) -> list:
        """Upsert Accounts, preferring stable external IDs over legacy keys."""
        results = []
        fallback_key_count = 0
        skipped_count = 0
        for deal in deals:
            external_id, key_source = _deal_external_id(deal)
            if not external_id:
                skipped_count += 1
                continue
            if key_source != "external_id":
                fallback_key_count += 1
            results.append(
                await self.upsert_record(
                    "Account", external_id_field, external_id, self._account_payload(deal)
                )
            )
        if fallback_key_count:
            log_safe_event(
                logger,
                logging.WARNING,
                "salesforce.account_legacy_keys",
                record_count=fallback_key_count,
            )
        if skipped_count:
            log_safe_event(
                logger,
                logging.WARNING,
                "salesforce.accounts_skipped",
                record_count=skipped_count,
            )
        return results

    async def push_opportunities(
        self, deals: list, external_id_field: str = "External_Id__c"
    ) -> list:
        """Upsert Opportunities, preferring stable external IDs over legacy keys."""
        results = []
        fallback_key_count = 0
        skipped_count = 0
        for deal in deals:
            external_id, key_source = _deal_external_id(deal)
            if not external_id:
                skipped_count += 1
                continue
            if key_source != "external_id":
                fallback_key_count += 1
            results.append(
                await self.upsert_record(
                    "Opportunity", external_id_field, external_id,
                    self._opportunity_payload(deal),
                )
            )
        if fallback_key_count:
            log_safe_event(
                logger,
                logging.WARNING,
                "salesforce.opportunity_legacy_keys",
                record_count=fallback_key_count,
            )
        if skipped_count:
            log_safe_event(
                logger,
                logging.WARNING,
                "salesforce.opportunities_skipped",
                record_count=skipped_count,
            )
        return results

    # ── Offline CSV fallback (original behaviour) ───────────────────────────

    def export_opportunities(self, deals: list) -> str:
        """Export deals to Salesforce-compatible CSV (offline fallback mode)."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = self.export_dir / f"salesforce_opportunities_{timestamp}.csv"

        with open(output_path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=[
                "Company", "Contact", "Title", "Email", "Phone",
                "Stage", "LeadSource", "Description", "Amount", "CloseDate"
            ])
            writer.writeheader()

            for deal in deals:
                writer.writerow(sanitize_csv_row({
                    "Company": deal.get("company", ""),
                    "Contact": deal.get("contact", ""),
                    "Title": deal.get("title", ""),
                    "Email": deal.get("email", ""),
                    "Phone": deal.get("phone", ""),
                    "Stage": self.STAGE_MAPPING.get(
                        deal.get("stage", "identified"), "Open - Not Contacted"
                    ),
                    "LeadSource": "AI Swarm",
                    "Description": deal.get("notes", ""),
                    "Amount": _deal_amount(deal),
                    "CloseDate": _deal_close_date(deal),
                }))

        return str(output_path)

    def import_leads(self, csv_path: str) -> list:
        """Import leads from Salesforce export."""
        leads = []
        with open(csv_path, "r") as f:
            reader = csv.DictReader(f)
            for row in reader:
                leads.append({
                    "company": row.get("Company", ""),
                    "contact": row.get("Contact", ""),
                    "title": row.get("Title", ""),
                    "email": row.get("Email", ""),
                    "stage": row.get("Stage", "Open - Not Contacted"),
                })
        return leads

    # ── High-level sync: API first, CSV fallback ────────────────────────────

    async def sync_opportunities(self, deals: list, prefer_api: bool = True) -> dict:
        """Sync deals to Salesforce, preferring the REST API.

        Falls back to the offline CSV export when credentials are missing or
        the API is unreachable. Returns ``{"mode": "api", "records": [...]}``
        or ``{"mode": "csv", "path": "..."}``.
        """
        if prefer_api and deals:
            try:
                await self.authenticate()
                records = await self.push_opportunities(deals)
                return {"mode": "api", "records": records}
            except (CRMConfigError, httpx.HTTPError) as e:
                log_safe_exception(
                    logger, logging.WARNING, "salesforce.sync_fallback", e
                )
            finally:
                await self.close()
        path = self.export_opportunities(deals)
        return {"mode": "csv", "path": path}

    async def close(self) -> None:
        """Close the underlying HTTP session (if one was opened)."""
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def __aenter__(self) -> "SalesforceSync":
        await self.authenticate()
        return self

    async def __aexit__(self, *exc) -> None:
        await self.close()


class HubSpotSync:
    """HubSpot CRM v3 integration — private-app token with offline CSV fallback."""

    HUBSPOT_FIELDS = [
        "Email", "First Name", "Last Name", "Company", "Title",
        "Phone", "Lifecycle Stage", "Lead Status"
    ]

    LIFECYCLE_MAPPING = {
        "identified": "Lead",
        "researched": "Lead",
        "connected": "Lead",
        "messaged": "Lead",
        "replied": "Marketing Qualified Lead",
        "call_booked": "Sales Qualified Lead",
        "call_completed": "Opportunity",
        "opportunity": "Opportunity",
        "proposal": "Opportunity",
        "negotiation": "Opportunity",
        "closed_won": "Customer",
        "closed_lost": "Other",
    }

    # HubSpot v3 API expects lowercase lifecycle values; the display-value
    # LIFECYCLE_MAPPING above is kept for the CSV export.
    LIFECYCLE_API_MAPPING = {
        "identified": "lead",
        "researched": "lead",
        "connected": "lead",
        "messaged": "lead",
        "replied": "marketingqualifiedlead",
        "call_booked": "salesqualifiedlead",
        "call_completed": "opportunity",
        "opportunity": "opportunity",
        "proposal": "opportunity",
        "negotiation": "opportunity",
        "closed_won": "customer",
        "closed_lost": "other",
    }

    API_BASE = "https://api.hubapi.com/crm/v3"

    def __init__(
        self,
        export_dir: str = "data/crm",
        api_key: str | None = None,
        client: httpx.AsyncClient | None = None,
    ):
        self.export_dir = Path(export_dir)
        self.export_dir.mkdir(parents=True, exist_ok=True)
        self.api_key = api_key or os.environ.get("HUBSPOT_API_KEY")
        self._client = client

    # ── Auth (REST API) ─────────────────────────────────────────────────────

    def _require_token(self) -> None:
        """Raise CRMConfigError naming the missing env var."""
        if not self.api_key:
            raise CRMConfigError(
                "Missing HubSpot API credentials: set the HUBSPOT_API_KEY "
                "environment variable (see .env.example)"
            )

    def _require_client(self) -> httpx.AsyncClient:
        if self._client is None:
            raise CRMConfigError("HubSpot HTTP client is not initialized")
        return self._client

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    # ── REST API operations ─────────────────────────────────────────────────

    async def create_object(self, object_type: str, properties: dict) -> dict:
        """POST /crm/v3/objects/{object_type} with a properties payload."""
        self._require_token()
        client = self._require_client()
        url = f"{self.API_BASE}/objects/{object_type}"
        try:
            resp = await client.post(
                url, json={"properties": properties}, headers=self._headers()
            )
            resp.raise_for_status()
        except httpx.HTTPStatusError as e:
            log_safe_exception(logger, logging.ERROR, "hubspot.create_failed", e)
            raise
        except httpx.HTTPError as e:
            log_safe_exception(logger, logging.ERROR, "hubspot.create_network", e)
            raise
        log_safe_event(
            logger, logging.INFO, "hubspot.created", status_code=resp.status_code
        )
        return _parse_json(resp)

    async def search_objects(
        self,
        object_type: str,
        filter_property: str,
        value: str,
        operator: str = "EQ",
        properties: list | None = None,
    ) -> list:
        """POST /crm/v3/objects/{object_type}/search with a single-property filter."""
        self._require_token()
        client = self._require_client()
        url = f"{self.API_BASE}/objects/{object_type}/search"
        body = {
            "filterGroups": [
                {
                    "filters": [
                        {
                            "propertyName": filter_property,
                            "operator": operator,
                            "value": value,
                        }
                    ]
                }
            ],
            "properties": properties or [filter_property],
            "limit": 1,
        }
        try:
            resp = await client.post(url, json=body, headers=self._headers())
            resp.raise_for_status()
        except httpx.HTTPStatusError as e:
            log_safe_exception(logger, logging.ERROR, "hubspot.search_failed", e)
            raise
        except httpx.HTTPError as e:
            log_safe_exception(logger, logging.ERROR, "hubspot.search_network", e)
            raise
        return _parse_json(resp).get("results", [])

    async def update_object(
        self, object_type: str, object_id: str, properties: dict
    ) -> dict:
        """PATCH /crm/v3/objects/{object_type}/{object_id}."""
        self._require_token()
        client = self._require_client()
        url = f"{self.API_BASE}/objects/{object_type}/{object_id}"
        try:
            resp = await client.patch(
                url, json={"properties": properties}, headers=self._headers()
            )
            resp.raise_for_status()
        except httpx.HTTPStatusError as e:
            log_safe_exception(logger, logging.ERROR, "hubspot.update_failed", e)
            raise
        except httpx.HTTPError as e:
            log_safe_exception(logger, logging.ERROR, "hubspot.update_network", e)
            raise
        log_safe_event(
            logger, logging.INFO, "hubspot.updated", status_code=resp.status_code
        )
        return _parse_json(resp)

    async def upsert_contact(self, properties: dict) -> dict:
        """Create or update a contact by email (search, then create/update)."""
        email = properties.get("email", "")
        existing = await self.search_objects("contacts", "email", email)
        if existing:
            updated = await self.update_object(
                "contacts", existing[0]["id"], properties
            )
            return {"created": False, **updated}
        created = await self.create_object("contacts", properties)
        return {"created": True, **created}

    async def upsert_company_by_domain(self, properties: dict, domain: str) -> dict:
        """Create or update a company by domain (search, then create/update)."""
        existing = await self.search_objects("companies", "domain", domain)
        if existing:
            updated = await self.update_object(
                "companies", existing[0]["id"], properties
            )
            return {"created": False, **updated}
        created = await self.create_object("companies", properties)
        return {"created": True, **created}

    def _contact_properties(self, contact: dict) -> dict:
        name_parts = (contact.get("contact", "") or "").split()
        first_name = name_parts[0] if name_parts else ""
        last_name = " ".join(name_parts[1:]) if len(name_parts) > 1 else ""
        return {
            "email": contact.get("email", ""),
            "firstname": first_name,
            "lastname": last_name,
            "jobtitle": contact.get("title", ""),
            "phone": contact.get("phone", ""),
            "lifecyclestage": self.LIFECYCLE_API_MAPPING.get(
                contact.get("stage", "identified"), "lead"
            ),
        }

    @staticmethod
    def _domain_from_email(email: str) -> str:
        if "@" in email:
            return email.split("@", 1)[1].strip()
        return ""

    async def push_contacts(self, contacts: list) -> list:
        """Upsert companies + contacts in HubSpot from the raw contact dicts."""
        results = []
        for contact in contacts:
            properties = self._contact_properties(contact)
            domain = self._domain_from_email(properties.get("email", ""))
            company = None
            if domain and contact.get("company"):
                company = await self.upsert_company_by_domain(
                    {"name": contact.get("company", ""), "domain": domain}, domain
                )
            person = await self.upsert_contact(properties)
            results.append({"contact": person, "company": company})
        return results

    # ── Offline CSV fallback (original behaviour) ───────────────────────────

    def export_contacts(self, contacts: list) -> str:
        """Export contacts to HubSpot-compatible CSV (offline fallback mode)."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = self.export_dir / f"hubspot_contacts_{timestamp}.csv"

        with open(output_path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=self.HUBSPOT_FIELDS)
            writer.writeheader()

            for contact in contacts:
                name_parts = contact.get("contact", "").split()
                first_name = name_parts[0] if name_parts else ""
                last_name = " ".join(name_parts[1:]) if len(name_parts) > 1 else ""

                writer.writerow(sanitize_csv_row({
                    "Email": contact.get("email", ""),
                    "First Name": first_name,
                    "Last Name": last_name,
                    "Company": contact.get("company", ""),
                    "Title": contact.get("title", ""),
                    "Phone": contact.get("phone", ""),
                    "Lifecycle Stage": self.LIFECYCLE_MAPPING.get(
                        contact.get("stage", "identified"), "Lead"
                    ),
                    "Lead Status": "New",
                }))

        return str(output_path)

    # ── High-level sync: API first, CSV fallback ────────────────────────────

    async def sync_contacts(self, contacts: list, prefer_api: bool = True) -> dict:
        """Sync contacts to HubSpot, preferring the REST API.

        Falls back to the offline CSV export when credentials are missing or
        the API is unreachable. Returns ``{"mode": "api", "records": [...]}``
        or ``{"mode": "csv", "path": "..."}``.
        """
        if prefer_api and contacts:
            try:
                self._require_token()
                if self._client is None:
                    self._client = httpx.AsyncClient(timeout=30.0)
                records = await self.push_contacts(contacts)
                return {"mode": "api", "records": records}
            except (CRMConfigError, httpx.HTTPError) as e:
                log_safe_exception(logger, logging.WARNING, "hubspot.sync_fallback", e)
            finally:
                await self.close()
        path = self.export_contacts(contacts)
        return {"mode": "csv", "path": path}

    async def close(self) -> None:
        """Close the underlying HTTP session (if one was opened)."""
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def __aenter__(self) -> "HubSpotSync":
        self._require_token()
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=30.0)
        return self

    async def __aexit__(self, *exc) -> None:
        await self.close()
