"""CRM stage/lifecycle mapping sanity checks (workflows.crm_sync)."""
from workflows.crm_sync import HubSpotSync, SalesforceSync

STAGE_MAPPING = SalesforceSync.STAGE_MAPPING
LIFECYCLE_MAPPING = HubSpotSync.LIFECYCLE_MAPPING


def test_crm_sync_imports():
    assert isinstance(STAGE_MAPPING, dict)
    assert isinstance(LIFECYCLE_MAPPING, dict)


def test_negotiation_is_not_closed_won():
    assert STAGE_MAPPING["negotiation"] != "Closed Won"


def test_closed_won_maps_to_closed_won():
    assert STAGE_MAPPING["closed_won"] == "Closed Won"


def test_closed_lost_is_not_evangelist():
    assert LIFECYCLE_MAPPING["closed_lost"] != "Evangelist"
