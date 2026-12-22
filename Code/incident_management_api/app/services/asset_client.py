import os
from typing import Any
from urllib.parse import quote

import httpx


ASSET_API_BASE_URL = os.getenv("ASSET_API_BASE_URL", "").rstrip("/")
ASSET_API_PATH_TEMPLATE = os.getenv(
    "ASSET_API_PATH_TEMPLATE", "/api/v1/assets/{asset_id}"
)
ASSET_API_TIMEOUT = float(os.getenv("ASSET_API_TIMEOUT_SECONDS", "5"))
ASSET_API_KEY = os.getenv("ASSET_API_KEY", "")
ASSET_API_EMPLOYEE_PATH_TEMPLATE = "/api/v1/assets/employee/{employee_id}"


def _request_asset_api(path: str, api_key: str | None = None) -> dict[str, Any]:
    effective_api_key = ASSET_API_KEY if api_key is None else api_key
    if not ASSET_API_BASE_URL or not effective_api_key:
        return {
            "status": "integration_not_configured",
            "message": (
                "Asset integration requires ASSET_API_BASE_URL and ASSET_API_KEY."
            ),
            "data": None,
        }

    url = f"{ASSET_API_BASE_URL}{path}"
    headers = {
        "X-API-Key": effective_api_key,
        "X-API-Source": "incident-management-api",
    }

    try:
        with httpx.Client(timeout=ASSET_API_TIMEOUT) as client:
            response = client.get(url, headers=headers)
    except httpx.TimeoutException:
        return {
            "status": "timeout",
            "message": "Asset API request timed out.",
            "data": None,
        }
    except httpx.RequestError:
        return {
            "status": "unavailable",
            "message": "Asset API is unavailable or could not be reached.",
            "data": None,
        }

    if response.status_code == 404:
        return {
            "status": "asset_not_found",
            "message": "The requested asset was not found by the Asset API.",
            "data": None,
        }

    if response.status_code >= 400:
        return {
            "status": "asset_api_error",
            "message": f"Asset API returned HTTP {response.status_code}.",
            "data": None,
        }

    try:
        data = response.json()
    except ValueError:
        return {
            "status": "invalid_asset_response",
            "message": "Asset API returned invalid JSON.",
            "data": None,
        }

    if not isinstance(data, (dict, list)):
        return {
            "status": "invalid_asset_response",
            "message": "Asset API response was not a JSON object or array.",
            "data": None,
        }

    return {
        "status": "retrieved",
        "message": "Asset data retrieved successfully.",
        "data": data,
    }


def get_asset_details(
    asset_id: str, api_key: str | None = None
) -> dict[str, Any]:
    path = ASSET_API_PATH_TEMPLATE.format(asset_id=quote(asset_id, safe=""))
    result = _request_asset_api(path, api_key)
    if result["status"] == "asset_not_found":
        result["message"] = f"Asset '{asset_id}' was not found by the Asset API."
    if result["status"] == "retrieved":
        asset = result["data"]
        if (
            not isinstance(asset, dict)
            or asset.get("asset_id") != asset_id
        ):
            return {
                "status": "invalid_asset_response",
                "message": "Asset API response did not match the requested asset.",
                "asset": None,
            }
        return {**result, "asset": asset}
    return {**result, "asset": None}


def get_assets_for_employee(
    employee_id: str, api_key: str | None = None
) -> dict[str, Any]:
    path = ASSET_API_EMPLOYEE_PATH_TEMPLATE.format(
        employee_id=quote(employee_id, safe="")
    )
    result = _request_asset_api(path, api_key)
    if result["status"] == "asset_not_found":
        result["message"] = (
            f"No assets assigned to employee '{employee_id}' were found "
            "by the Asset API."
        )
    if result["status"] == "retrieved":
        assets = result["data"]
        if not isinstance(assets, list) or any(
            not isinstance(asset, dict)
            or not isinstance(asset.get("asset_id"), str)
            for asset in assets
        ):
            return {
                "status": "invalid_asset_response",
                "message": "Asset API response did not contain a valid asset list.",
                "assets": None,
            }
        return {**result, "assets": assets}
    return {**result, "assets": None}
