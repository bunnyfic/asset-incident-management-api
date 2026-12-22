import os
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    os.environ["INCIDENT_DB_PATH"] = str(tmp_path / "test.db")

    import app.database as database
    from app.services import asset_client

    database.DATABASE_PATH = Path(os.environ["INCIDENT_DB_PATH"])
    database.init_db()
    monkeypatch.setattr(asset_client, "ASSET_API_BASE_URL", "")
    monkeypatch.setattr(asset_client, "ASSET_API_KEY", "")

    from app.main import app

    with TestClient(app) as test_client:
        yield test_client


VALID_INCIDENT = {
    "employee_name": "Rahul",
    "employee_id": "EMP1001",
    "employee_email": "rahul@gmail.com",
    "description": "Laptop is not connecting to Wi-Fi",
    "priority": "High",
    "asset_id": "AST1001",
}


def test_health(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["message"] == "IT Incident Management API is running"


def test_workbench_page_is_available(client):
    response = client.get("/dashboard")
    assert response.status_code == 200
    assert "Incident API Workbench" in response.text
    assert 'role="tablist"' in response.text
    assert 'id="asset-api-key"' in response.text


def test_create_list_get_and_update(client):
    created = client.post("/incidents", json=VALID_INCIDENT)
    assert created.status_code == 201
    incident_id = created.json()["incident_id"]

    listed = client.get("/incidents")
    assert listed.status_code == 200
    listed_incident = next(
        item for item in listed.json() if item["incident_id"] == incident_id
    )
    assert listed_incident["employee_id"] == "EMP1001"

    retrieved = client.get(f"/incidents/{incident_id}")
    assert retrieved.status_code == 200
    assert retrieved.json()["employee_email"] == "rahul@gmail.com"
    assert retrieved.json()["employee_id"] == "EMP1001"

    in_progress = client.patch(
        f"/incidents/{incident_id}/status", json={"status": "In Progress"}
    )
    assert in_progress.status_code == 200
    assert in_progress.json()["status"] == "In Progress"

    resolved = client.patch(
        f"/incidents/{incident_id}/status", json={"status": "Resolved"}
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "Resolved"


def test_missing_field_validation(client):
    payload = dict(VALID_INCIDENT)
    del payload["description"]
    assert client.post("/incidents", json=payload).status_code == 422


def test_employee_id_is_optional(client):
    payload = dict(VALID_INCIDENT)
    del payload["employee_id"]

    created = client.post("/incidents", json=payload)

    assert created.status_code == 201
    assert created.json()["employee_id"] is None

    retrieved = client.get(f"/incidents/{created.json()['incident_id']}")
    assert retrieved.status_code == 200
    assert retrieved.json()["employee_id"] is None


def test_existing_database_migrates_employee_id_column(tmp_path, monkeypatch):
    from app import database

    db_path = tmp_path / "legacy.db"
    monkeypatch.setattr(database, "DATABASE_PATH", db_path)
    with sqlite3.connect(db_path) as connection:
        connection.execute(
            """
            CREATE TABLE incidents (
                incident_id TEXT PRIMARY KEY,
                employee_name TEXT NOT NULL,
                employee_email TEXT NOT NULL,
                description TEXT NOT NULL,
                priority TEXT NOT NULL,
                status TEXT NOT NULL,
                asset_id TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            INSERT INTO incidents VALUES (
                'INC-LEGACY', 'Rahul', 'rahul@gmail.com', 'Laptop issue',
                'High', 'Open', NULL, '2026-01-01T00:00:00+00:00'
            )
            """
        )

    database.init_db()

    existing = database.get_incident("INC-LEGACY")
    assert existing is not None
    assert existing["employee_id"] is None


def test_invalid_email_and_priority(client):
    invalid_email = dict(VALID_INCIDENT, employee_email="not-an-email")
    assert client.post("/incidents", json=invalid_email).status_code == 422

    invalid_priority = dict(VALID_INCIDENT, priority="Critical")
    assert client.post("/incidents", json=invalid_priority).status_code == 422


def test_unknown_incident(client):
    assert client.get("/incidents/INC-UNKNOWN").status_code == 404
    assert client.patch(
        "/incidents/INC-UNKNOWN/status", json={"status": "Open"}
    ).status_code == 404


def test_asset_integration_is_clear_when_not_configured(client, monkeypatch):
    monkeypatch.setattr("app.services.asset_client.ASSET_API_BASE_URL", "")
    created = client.post("/incidents", json=VALID_INCIDENT)
    incident_id = created.json()["incident_id"]

    response = client.get(f"/incidents/{incident_id}/with-asset")
    assert response.status_code == 200
    assert response.json()["asset"] is None
    assert response.json()["asset_integration"]["status"] == "integration_not_configured"


def test_asset_client_sends_configured_api_key(monkeypatch):
    from app.services import asset_client

    sent_request = {}

    class FakeResponse:
        status_code = 200

        @staticmethod
        def json():
            return {"asset_id": "AST1001"}

    class FakeClient:
        def __init__(self, timeout):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return False

        def get(self, url, headers=None):
            sent_request["url"] = url
            sent_request["headers"] = headers
            return FakeResponse()

    monkeypatch.setattr(asset_client, "ASSET_API_BASE_URL", "http://asset-api")
    monkeypatch.setattr(
        asset_client,
        "ASSET_API_PATH_TEMPLATE",
        "/api/v1/assets/{asset_id}",
    )
    monkeypatch.setattr(asset_client, "ASSET_API_KEY", "test-only-key")
    monkeypatch.setattr(asset_client.httpx, "Client", FakeClient)

    result = asset_client.get_asset_details("AST1001")

    assert result["status"] == "retrieved"
    assert sent_request["url"] == "http://asset-api/api/v1/assets/AST1001"
    assert sent_request["headers"] == {
        "X-API-Key": "test-only-key",
        "X-API-Source": "incident-management-api",
    }


def test_employee_asset_client_calls_asset_api_endpoint(monkeypatch):
    from app.services import asset_client

    sent_request = {}

    class FakeResponse:
        status_code = 200

        @staticmethod
        def json():
            return [{"asset_id": "AST501"}]

    class FakeClient:
        def __init__(self, timeout):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return False

        def get(self, url, headers=None):
            sent_request["url"] = url
            sent_request["headers"] = headers
            return FakeResponse()

    monkeypatch.setattr(asset_client, "ASSET_API_BASE_URL", "http://asset-api")
    monkeypatch.setattr(asset_client, "ASSET_API_KEY", "test-only-key")
    monkeypatch.setattr(asset_client.httpx, "Client", FakeClient)

    result = asset_client.get_assets_for_employee("EMP101")

    assert result["status"] == "retrieved"
    assert result["assets"] == [{"asset_id": "AST501"}]
    assert sent_request["url"] == (
        "http://asset-api/api/v1/assets/employee/EMP101"
    )
    assert sent_request["headers"] == {
        "X-API-Key": "test-only-key",
        "X-API-Source": "incident-management-api",
    }


def test_asset_client_accepts_workbench_key_override(monkeypatch):
    from app.services import asset_client

    sent_request = {}

    class FakeResponse:
        status_code = 200

        @staticmethod
        def json():
            return {"asset_id": "AST1001"}

    class FakeClient:
        def __init__(self, timeout):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return False

        def get(self, url, headers=None):
            sent_request["headers"] = headers
            return FakeResponse()

    monkeypatch.setattr(asset_client, "ASSET_API_BASE_URL", "http://asset-api")
    monkeypatch.setattr(asset_client, "ASSET_API_KEY", "")
    monkeypatch.setattr(asset_client.httpx, "Client", FakeClient)

    result = asset_client.get_asset_details(
        "AST1001", api_key="browser-session-key"
    )

    assert result["status"] == "retrieved"
    assert sent_request["headers"] == {
        "X-API-Key": "browser-session-key",
        "X-API-Source": "incident-management-api",
    }


def test_create_incident_resolves_asset_for_employee(client, monkeypatch):
    from app.services import asset_client

    monkeypatch.setattr(asset_client, "ASSET_API_BASE_URL", "http://asset-api")
    monkeypatch.setattr(
        asset_client,
        "get_assets_for_employee",
        lambda employee_id, api_key=None: {
            "status": "retrieved",
            "message": "Asset data retrieved successfully.",
            "assets": [
                {
                    "asset_id": "AST501",
                    "employee_id": employee_id,
                    "status": "Assigned",
                }
            ],
        },
    )
    payload = dict(VALID_INCIDENT, asset_id=None, employee_id="EMP101")

    response = client.post("/incidents", json=payload)

    assert response.status_code == 201
    assert response.json()["asset_id"] == "AST501"
    assert response.json()["asset"]["employee_id"] == "EMP101"
    assert response.json()["assets"][0]["status"] == "Assigned"
    incident = client.get(f"/incidents/{response.json()['incident_id']}")
    assert incident.json()["asset_id"] == "AST501"


def test_create_incident_returns_all_employee_assets_without_selecting_one(
    client, monkeypatch
):
    from app.services import asset_client

    monkeypatch.setattr(asset_client, "ASSET_API_BASE_URL", "http://asset-api")
    monkeypatch.setattr(
        asset_client,
        "get_assets_for_employee",
        lambda employee_id, api_key=None: {
            "status": "retrieved",
            "message": "Asset data retrieved successfully.",
            "assets": [
                {"asset_id": "AST501", "status": "Assigned"},
                {"asset_id": "AST502", "status": "Under Maintenance"},
            ],
        },
    )
    payload = dict(VALID_INCIDENT, asset_id=None, employee_id="EMP101")

    response = client.post("/incidents", json=payload)

    assert response.status_code == 201
    assert response.json()["asset_id"] is None
    assert response.json()["asset"] is None
    assert response.json()["assets"] == [
        {"asset_id": "AST501", "status": "Assigned"},
        {"asset_id": "AST502", "status": "Under Maintenance"},
    ]
    incident_id = response.json()["incident_id"]
    incident = client.get(f"/incidents/{incident_id}")
    assert incident.json()["asset_id"] is None
    assert incident.json()["employee_id"] == "EMP101"

    refreshed = client.get(f"/incidents/{incident_id}/with-asset")
    assert refreshed.status_code == 200
    assert refreshed.json()["assets"] == response.json()["assets"]


def test_create_incident_rejects_asset_not_found_by_configured_api(
    client, monkeypatch
):
    from app.services import asset_client

    monkeypatch.setattr(asset_client, "ASSET_API_BASE_URL", "http://asset-api")
    monkeypatch.setattr(
        asset_client,
        "get_asset_details",
        lambda asset_id, api_key=None: {
            "status": "asset_not_found",
            "message": f"Asset '{asset_id}' was not found by the Asset API.",
            "asset": None,
        },
    )

    response = client.post("/incidents", json=VALID_INCIDENT)

    assert response.status_code == 404
    assert client.get("/incidents").json() == []


def test_workbench_asset_key_is_forwarded_for_the_upstream_lookup(
    client, monkeypatch
):
    from app.services import asset_client

    forwarded = {}
    monkeypatch.setattr(asset_client, "ASSET_API_BASE_URL", "http://asset-api")

    def fake_get_asset_details(asset_id, api_key=None):
        forwarded["asset_id"] = asset_id
        forwarded["api_key"] = api_key
        return {
            "status": "retrieved",
            "message": "Asset details retrieved successfully.",
            "asset": {"asset_id": asset_id},
        }

    monkeypatch.setattr(asset_client, "get_asset_details", fake_get_asset_details)
    response = client.post(
        "/incidents",
        json=VALID_INCIDENT,
        headers={"X-Asset-API-Key": "browser-session-key"},
    )

    assert response.status_code == 201
    assert forwarded == {
        "asset_id": "AST1001",
        "api_key": "browser-session-key",
    }
