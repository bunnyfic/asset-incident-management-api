import secrets
from datetime import datetime, timezone

from fastapi import APIRouter, Header, HTTPException, status

from app import database
from app.schemas import IncidentCreate, IncidentResponse, StatusUpdate
from app.services import asset_client


router = APIRouter(prefix="/incidents", tags=["Incidents"])


def generate_incident_id() -> str:
    return f"INC-{secrets.token_hex(4).upper()}"


@router.post("", status_code=status.HTTP_201_CREATED)
def create_incident(
    payload: IncidentCreate,
    asset_api_key: str | None = Header(default=None, alias="X-Asset-API-Key"),
) -> dict:
    asset = None
    employee_assets = None
    asset_integration = {
        "status": "not_requested",
        "message": "No employee or asset lookup was requested.",
    }

    if payload.asset_id:
        asset_integration = asset_client.get_asset_details(
            payload.asset_id, api_key=asset_api_key
        )
        if asset_client.ASSET_API_BASE_URL:
            _raise_for_asset_lookup(asset_integration)
            asset = asset_integration["asset"]
    elif payload.employee_id:
        asset_integration = asset_client.get_assets_for_employee(
            payload.employee_id, api_key=asset_api_key
        )
        if asset_client.ASSET_API_BASE_URL:
            _raise_for_asset_lookup(asset_integration)
            employee_assets = asset_integration["assets"]
            if not employee_assets:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=asset_integration["message"],
                )
            if len(employee_assets) == 1:
                asset = employee_assets[0]

    linked_asset_id = asset["asset_id"] if asset else payload.asset_id
    incident_id = generate_incident_id()
    record = {
        "incident_id": incident_id,
        "employee_name": payload.employee_name,
        "employee_id": payload.employee_id,
        "employee_email": payload.employee_email,
        "description": payload.description,
        "priority": payload.priority,
        "status": "Open",
        "asset_id": linked_asset_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    database.create_incident(record)
    response = {
        "message": "Incident created successfully",
        "incident_id": incident_id,
        "employee_id": payload.employee_id,
        "status": "Open",
        "asset_id": linked_asset_id,
        "asset": asset,
        "asset_integration": {
            "status": asset_integration["status"],
            "message": asset_integration["message"],
        },
    }
    if employee_assets is not None:
        response["assets"] = employee_assets
    return response


@router.get("", response_model=list[IncidentResponse])
def list_incidents() -> list[dict]:
    return database.list_incidents()


@router.get("/{incident_id}", response_model=IncidentResponse)
def get_incident(incident_id: str) -> dict:
    incident = database.get_incident(incident_id)
    if incident is None:
        raise HTTPException(status_code=404, detail="Incident not found")
    return incident


@router.patch("/{incident_id}/status", response_model=IncidentResponse)
def update_status(incident_id: str, payload: StatusUpdate) -> dict:
    incident = database.update_incident_status(incident_id, payload.status)
    if incident is None:
        raise HTTPException(status_code=404, detail="Incident not found")
    return incident


@router.get("/{incident_id}/with-asset")
def get_incident_with_asset(
    incident_id: str,
    asset_api_key: str | None = Header(default=None, alias="X-Asset-API-Key"),
) -> dict:
    incident = database.get_incident(incident_id)
    if incident is None:
        raise HTTPException(status_code=404, detail="Incident not found")

    assets = None
    asset = None
    if incident["asset_id"]:
        asset_result = asset_client.get_asset_details(
            incident["asset_id"], api_key=asset_api_key
        )
        asset = asset_result["asset"]
        assets = [asset] if asset is not None else None
    elif incident["employee_id"]:
        asset_result = asset_client.get_assets_for_employee(
            incident["employee_id"], api_key=asset_api_key
        )
        assets = asset_result["assets"]
        if assets and len(assets) == 1:
            asset = assets[0]
    else:
        asset_result = {
            "status": "not_requested",
            "message": "This incident has no asset ID or employee ID.",
        }
        assets = []

    return {
        "incident": incident,
        "asset": asset,
        "assets": assets,
        "asset_integration": {
            "status": asset_result["status"],
            "message": asset_result["message"],
        },
    }


def _raise_for_asset_lookup(result: dict) -> None:
    error_status = result["status"]
    if error_status == "retrieved":
        return

    http_status = {
        "asset_not_found": status.HTTP_404_NOT_FOUND,
        "integration_not_configured": status.HTTP_503_SERVICE_UNAVAILABLE,
        "timeout": status.HTTP_503_SERVICE_UNAVAILABLE,
        "unavailable": status.HTTP_503_SERVICE_UNAVAILABLE,
    }.get(error_status, status.HTTP_502_BAD_GATEWAY)
    raise HTTPException(status_code=http_status, detail=result["message"])
