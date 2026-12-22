import pytest
from fastapi.testclient import TestClient

from .conftest import asset_payload


def create_asset(
    client: TestClient, **overrides: object
) -> dict[str, object]:
    response = client.post("/api/v1/assets", json=asset_payload(**overrides))
    assert response.status_code == 201
    return response.json()


def test_health_check(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_asset_routes_require_api_key_and_health_is_public(
    client: TestClient,
) -> None:
    anonymous_client = TestClient(client.app)
    missing_key = anonymous_client.get("/api/v1/assets")
    missing_key_synthetic = anonymous_client.get("/api/v1/assets/synthetic")
    missing_key_incidents = anonymous_client.get("/api/v1/incidents/open")
    invalid_key = client.get(
        "/api/v1/assets", headers={"X-API-Key": "incorrect-key"}
    )
    invalid_key_synthetic = client.get(
        "/api/v1/assets/synthetic", headers={"X-API-Key": "incorrect-key"}
    )
    activity_without_key = anonymous_client.get("/api/v1/activity")
    health = anonymous_client.get("/api/v1/health")
    openapi = anonymous_client.get("/openapi.json").json()
    assert missing_key.status_code == 401
    assert missing_key_synthetic.status_code == 401
    assert missing_key_incidents.status_code == 401
    assert invalid_key.status_code == 401
    assert invalid_key_synthetic.status_code == 401
    assert activity_without_key.status_code == 401
    assert missing_key.json()["detail"] == "Invalid or missing API key"
    assert health.status_code == 200
    assert openapi["paths"]["/api/v1/assets"]["get"]["security"]
    assert "security" not in openapi["paths"]["/api/v1/health"]["get"]


def test_asset_routes_fail_closed_if_api_key_is_unconfigured(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("ASSET_API_KEY")
    response = client.get("/api/v1/assets")
    synthetic = client.get("/api/v1/assets/synthetic")
    activity = client.get("/api/v1/activity")
    open_incidents = client.get("/api/v1/incidents/open")
    old_dashboard_assets = client.get("/dashboard/data/assets")
    old_dashboard_activity = client.get("/dashboard/data/activity")
    assert response.status_code == 503
    assert synthetic.status_code == 503
    assert response.json()["detail"] == "Asset API authentication is not configured"
    assert activity.status_code == 503
    assert open_incidents.status_code == 503
    assert old_dashboard_assets.status_code == 404
    assert old_dashboard_activity.status_code == 404


def test_dashboard_and_recent_activity_show_api_data(client: TestClient) -> None:
    dashboard = client.get("/dashboard")
    assert dashboard.status_code == 200
    assert "Asset Service" in dashboard.text
    assert 'id="api-key"' in dashboard.text
    assert "assetDashboardApiKey" in dashboard.text
    assert 'getJson("/api/v1/assets?limit=500", true)' in dashboard.text
    assert "/api/v1/activity?limit=50" in dashboard.text
    assert 'getJson("/api/v1/incidents/open", true)' in dashboard.text
    assert 'id="ticket-sidebar"' in dashboard.text
    assert 'id="ticket-detail"' in dashboard.text
    assert '"X-API-Key": state.apiKey' in dashboard.text

    client.get(
        "/api/v1/health",
        headers={"X-API-Dashboard": "asset-dashboard"},
    )
    created = client.post("/api/v1/assets", json=asset_payload())
    assert created.status_code == 201
    activity = client.get("/api/v1/activity?limit=10")
    assert activity.status_code == 200

    create_event = next(
        event
        for event in activity.json()
        if event["method"] == "POST" and event["path"] == "/api/v1/assets"
    )
    assert create_event["status_code"] == 201
    assert create_event["source"] == "API client"
    assert create_event["request_body"]["asset_id"] == "AST501"
    assert create_event["response_body"]["status"] == "Assigned"
    assert not any(
        event["source"] == "Dashboard" for event in activity.json()
    )
    dashboard_activity = client.get(
        "/api/v1/activity?limit=10",
        headers={"X-API-Dashboard": "asset-dashboard"},
    )
    dashboard_assets = client.get(
        "/api/v1/assets/synthetic?limit=10",
        headers={"X-API-Dashboard": "asset-dashboard"},
    )
    assert dashboard_activity.status_code == 200
    assert dashboard_assets.status_code == 200
    assert any(
        event["path"] == "/api/v1/assets" for event in dashboard_activity.json()
    )
    assert dashboard_assets.json()[0]["asset_id"] == "AST1001"


def test_synthetic_asset_route_serves_json_fixture(client: TestClient) -> None:
    response = client.get("/api/v1/assets/synthetic?limit=500")

    assert response.status_code == 200
    assets = response.json()
    assert len(assets) == 60
    assert assets[0]["asset_id"] == "AST1001"
    assert assets[-1]["asset_id"] == "AST1060"
    assert assets[0]["manufacturer_model"] == "Lenovo ThinkPad T14 Gen 4"


def test_activity_identifies_incident_api_calls(client: TestClient) -> None:
    response = client.get(
        "/api/v1/assets/AST501",
        headers={"X-API-Source": "incident-management-api"},
    )
    assert response.status_code == 404

    activity = client.get("/api/v1/activity?limit=10").json()
    incident_event = next(
        event
        for event in activity
        if event["path"] == "/api/v1/assets/AST501"
    )
    assert incident_event["source"] == "Incident Management API"
    assert incident_event["status_code"] == 404


def test_open_incidents_feed_returns_linked_active_incidents(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.services import incident_client

    expected_url = "http://incident-api/incidents"
    requested_urls: list[str] = []
    upstream_incidents = [
        {
            "incident_id": "INC-OPEN",
            "employee_name": "Avery",
            "employee_id": "EMP101",
            "description": "Laptop will not start",
            "priority": "High",
            "status": "Open",
            "asset_id": "AST501",
            "created_at": "2026-12-22T09:00:00+00:00",
        },
        {
            "incident_id": "INC-PROGRESS",
            "employee_name": "Jordan",
            "employee_id": "EMP102",
            "description": "Laptop needs repair",
            "priority": "Medium",
            "status": "In Progress",
            "asset_id": "AST502",
            "created_at": "2026-12-22T08:00:00+00:00",
        },
        {
            "incident_id": "INC-RESOLVED",
            "employee_name": "Taylor",
            "employee_id": "EMP103",
            "description": "Resolved issue",
            "priority": "Low",
            "status": "Resolved",
            "asset_id": "AST503",
            "created_at": "2026-12-21T08:00:00+00:00",
        },
        {
            "incident_id": "INC-UNLINKED",
            "employee_name": "Casey",
            "employee_id": "EMP104",
            "description": "No asset attached",
            "priority": "Low",
            "status": "Open",
            "asset_id": None,
            "created_at": "2026-12-21T09:00:00+00:00",
        },
    ]

    class FakeResponse:
        status_code = 200

        @staticmethod
        def json() -> list[dict[str, object]]:
            return upstream_incidents

    class FakeClient:
        def __init__(self, timeout: float) -> None:
            pass

        def __enter__(self) -> "FakeClient":
            return self

        def __exit__(self, exc_type, exc_value, traceback) -> bool:
            return False

        def get(self, url: str) -> FakeResponse:
            requested_urls.append(url)
            return FakeResponse()

    monkeypatch.setattr(
        incident_client, "INCIDENT_API_BASE_URL", "http://incident-api"
    )
    monkeypatch.setattr(incident_client.httpx, "Client", FakeClient)

    response = client.get("/api/v1/incidents/open")

    assert response.status_code == 200
    assert requested_urls == [expected_url]
    assert [item["incident_id"] for item in response.json()] == [
        "INC-OPEN",
        "INC-PROGRESS",
    ]


def test_open_incidents_feed_explains_missing_incident_api(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.services import incident_client

    monkeypatch.setattr(incident_client, "INCIDENT_API_BASE_URL", "")

    response = client.get("/api/v1/incidents/open")

    assert response.status_code == 503
    assert response.json()["detail"] == "Incident API integration is not configured."


def test_create_asset_sets_assigned_status(client: TestClient) -> None:
    asset = create_asset(client)
    assert asset["status"] == "Assigned"
    assert asset["employee_id"] == "EMP101"


def test_create_asset_without_employee_defaults_to_available(
    client: TestClient,
) -> None:
    asset = create_asset(
        client, asset_id="AST502", employee_id=None, serial_number="DL-5420-002"
    )
    assert asset["status"] == "Available"


@pytest.mark.parametrize(
    ("payload", "duplicate_field"),
    [
        (asset_payload(), "asset_id"),
        (asset_payload(asset_id="AST502"), "serial_number"),
    ],
)
def test_create_rejects_duplicate_values(
    client: TestClient,
    payload: dict[str, object],
    duplicate_field: str,
) -> None:
    first = asset_payload()
    if duplicate_field == "serial_number":
        first["asset_id"] = "AST502"
    assert client.post("/api/v1/assets", json=first).status_code == 201
    response = client.post("/api/v1/assets", json=payload)
    assert response.status_code == 409
    assert response.json()["detail"]


def test_get_asset_and_unknown_asset(client: TestClient) -> None:
    create_asset(client)
    found = client.get("/api/v1/assets/AST501")
    missing = client.get("/api/v1/assets/AST999")
    assert found.status_code == 200
    assert found.json()["asset_id"] == "AST501"
    assert missing.status_code == 404
    assert missing.json()["detail"]


def test_list_assets_filters_and_pagination(client: TestClient) -> None:
    create_asset(client)
    create_asset(
        client,
        asset_id="AST502",
        employee_id=None,
        device_type="Printer",
        manufacturer_model="HP LaserJet",
        serial_number="HP-001",
        location="Floor 3",
    )
    create_asset(
        client,
        asset_id="AST503",
        employee_id="EMP202",
        device_type="Laptop",
        manufacturer_model="Lenovo ThinkPad",
        serial_number="LN-001",
        location="Floor 2",
    )

    assert len(client.get("/api/v1/assets?status=Assigned").json()) == 2
    devices = client.get("/api/v1/assets?device_type=lApToP").json()
    assert len(devices) == 2
    locations = client.get("/api/v1/assets?location=fLoOr%202").json()
    assert len(locations) == 2
    page = client.get("/api/v1/assets?skip=1&limit=1")
    assert page.status_code == 200
    assert [item["asset_id"] for item in page.json()] == ["AST502"]


def test_list_rejects_invalid_pagination(client: TestClient) -> None:
    assert client.get("/api/v1/assets?skip=-1").status_code == 422
    assert client.get("/api/v1/assets?limit=501").status_code == 422


def test_get_assets_by_employee_and_unknown_employee(client: TestClient) -> None:
    create_asset(client)
    found = client.get("/api/v1/assets/employee/EMP101")
    missing = client.get("/api/v1/assets/employee/EMP999")
    assert found.status_code == 200
    assert found.json()[0]["employee_id"] == "EMP101"
    assert missing.status_code == 404


def test_incident_api_asset_lookup_and_repair_workflow(client: TestClient) -> None:
    create_asset(client)

    employee_assets = client.get("/api/v1/assets/employee/EMP101")
    assert employee_assets.status_code == 200
    assert len(employee_assets.json()) == 1
    asset = employee_assets.json()[0]
    assert asset["asset_id"] == "AST501"
    assert asset["device_type"] == "Laptop"
    assert asset["manufacturer_model"] == "Dell Latitude 5420"

    asset_details = client.get(f"/api/v1/assets/{asset['asset_id']}")
    assert asset_details.status_code == 200
    assert asset_details.json() == asset

    maintenance_update = client.patch(
        f"/api/v1/assets/{asset['asset_id']}",
        json={"status": "Under Maintenance"},
    )
    assert maintenance_update.status_code == 200
    assert maintenance_update.json()["status"] == "Under Maintenance"

    refreshed_asset = client.get(f"/api/v1/assets/{asset['asset_id']}")
    assert refreshed_asset.status_code == 200
    assert refreshed_asset.json()["status"] == "Under Maintenance"


@pytest.mark.parametrize(
    ("overrides", "expected_status"),
    [
        ({"status": "Broken"}, 422),
        ({"asset_id": "BAD501"}, 422),
        ({"employee_id": "BAD101"}, 422),
    ],
)
def test_create_validation_errors(
    client: TestClient, overrides: dict[str, object], expected_status: int
) -> None:
    response = client.post("/api/v1/assets", json=asset_payload(**overrides))
    assert response.status_code == expected_status
    assert response.json()["detail"]


def test_retired_asset_cannot_have_employee(client: TestClient) -> None:
    response = client.post(
        "/api/v1/assets",
        json=asset_payload(status="Retired"),
    )
    assert response.status_code == 422
    assert response.json()["detail"]


def test_patch_status_to_under_maintenance(client: TestClient) -> None:
    create_asset(client)
    patched = client.patch("/api/v1/assets/AST501", json={"status": "Under Maintenance"})
    fetched = client.get("/api/v1/assets/AST501")
    assert patched.status_code == 200
    assert patched.json()["status"] == "Under Maintenance"
    assert fetched.json()["status"] == "Under Maintenance"
    assert fetched.json()["employee_id"] == "EMP101"


def test_patch_retired_auto_clears_employee(client: TestClient) -> None:
    create_asset(client)
    response = client.patch("/api/v1/assets/AST501", json={"status": "Retired"})
    assert response.status_code == 200
    assert response.json()["employee_id"] is None


def test_put_performs_partial_update(client: TestClient) -> None:
    create_asset(client)
    response = client.put(
        "/api/v1/assets/AST501", json={"location": "Floor 4"}
    )
    assert response.status_code == 200
    assert response.json()["location"] == "Floor 4"
    assert response.json()["serial_number"] == "DL-5420-001"


def test_update_rejects_existing_serial_number(client: TestClient) -> None:
    create_asset(client)
    create_asset(
        client,
        asset_id="AST502",
        employee_id="EMP202",
        serial_number="DL-5420-002",
    )
    response = client.patch(
        "/api/v1/assets/AST501", json={"serial_number": "DL-5420-002"}
    )
    assert response.status_code == 409
    assert response.json()["detail"]


@pytest.mark.parametrize(
    "payload",
    [
        {"device_type": None},
        {"manufacturer_model": None},
        {"serial_number": None},
        {"status": None},
    ],
)
def test_update_rejects_null_required_fields(
    client: TestClient, payload: dict[str, object]
) -> None:
    create_asset(client)
    response = client.patch("/api/v1/assets/AST501", json=payload)
    assert response.status_code == 422
    assert response.json()["detail"]


def test_update_rejects_assignment_rule_violation(client: TestClient) -> None:
    create_asset(client)
    response = client.patch(
        "/api/v1/assets/AST501", json={"status": "Assigned", "employee_id": None}
    )
    assert response.status_code == 422


def test_update_cannot_change_asset_id(client: TestClient) -> None:
    create_asset(client)
    response = client.patch("/api/v1/assets/AST501", json={"asset_id": "AST900"})
    assert response.status_code == 422
