import os
from typing import Any

import httpx
from fastapi import HTTPException
from pydantic import ValidationError

from ..schemas import LinkedIncident

INCIDENT_API_BASE_URL = os.getenv(
    "INCIDENT_API_BASE_URL", "http://127.0.0.1:8000"
).rstrip("/")
INCIDENT_API_TIMEOUT = float(os.getenv("INCIDENT_API_TIMEOUT_SECONDS", "5"))
ACTIVE_STATUSES = {"Open", "In Progress"}


def get_linked_open_incidents() -> list[dict[str, Any]]:
    if not INCIDENT_API_BASE_URL:
        raise HTTPException(
            status_code=503,
            detail="Incident API integration is not configured.",
        )

    try:
        with httpx.Client(timeout=INCIDENT_API_TIMEOUT) as client:
            response = client.get(f"{INCIDENT_API_BASE_URL}/incidents")
    except httpx.TimeoutException as exc:
        raise HTTPException(
            status_code=504,
            detail="Incident API did not respond before the request timed out.",
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=503,
            detail="Incident API is unavailable or could not be reached.",
        ) from exc

    if response.status_code >= 400:
        raise HTTPException(
            status_code=502,
            detail=f"Incident API returned HTTP {response.status_code}.",
        )

    try:
        incidents = response.json()
    except ValueError as exc:
        raise HTTPException(
            status_code=502,
            detail="Incident API returned invalid JSON.",
        ) from exc

    if not isinstance(incidents, list) or any(
        not isinstance(incident, dict) for incident in incidents
    ):
        raise HTTPException(
            status_code=502,
            detail="Incident API returned an invalid incident list.",
        )

    linked_incidents = []
    for incident in incidents:
        if incident.get("status") not in ACTIVE_STATUSES:
            continue
        if not incident.get("asset_id"):
            continue
        try:
            linked_incidents.append(LinkedIncident.model_validate(incident).model_dump())
        except ValidationError as exc:
            raise HTTPException(
                status_code=502,
                detail="Incident API returned an invalid linked incident.",
            ) from exc

    return linked_incidents
