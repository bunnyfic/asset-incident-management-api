# IT Incident Management API - API 1

This is the Incident Management service for the two-API ITSM project. It stores incidents in SQLite and can look up asset details from the separately running Asset Management API over HTTP.

Incident creation accepts an optional `employee_id`. When provided, it is stored and included in create, list, and detail responses. Existing database records are preserved during the schema update and return `employee_id: null`.

## Setup

From the workspace root:

```powershell
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install -r incident_management_api\\requirements.txt
```

Copy `.env.example` to `.env` if you use an environment loader. FastAPI does not load `.env` automatically; set variables in PowerShell or start it through an environment-aware process manager.

## Run

From the `Code` workspace root:

```powershell
cd ..\asset-service
.\run-integrated.ps1
```

The shared launcher starts both APIs with the same environment variables. Do not start the Incident API in a separate terminal unless you also set `ASSET_API_KEY` and `ASSET_API_BASE_URL` there.

Open:

- Workbench: http://localhost:8000/dashboard
- Swagger UI: http://localhost:8000/docs
- Health: http://localhost:8000/

The workbench has **Create incident**, **Incident records**, and **API console** tabs. Its overview shows incident totals by lifecycle status. The records tab supports search and status/priority filters, detail and Asset API lookups, and status updates without leaving the register. Requests run through the Incident API; a plain-language outcome, HTTP status, and duration appear in the response panel, with the complete JSON response available on demand.

## Connect to the Asset API

Start the Asset API on port `8001` and configure the Incident API with the same API key:

- `ASSET_API_BASE_URL`: base URL of API 2, for example `http://localhost:8001`
- `ASSET_API_PATH_TEMPLATE`: default `/api/v1/assets/{asset_id}`
- `ASSET_API_TIMEOUT_SECONDS`: default `5`
- `ASSET_API_KEY`: optional server-side fallback key. API 1 sends the effective key to API 2 in the `X-API-Key` request header.

When an incident includes an `asset_id`, API 1 retrieves that asset before saving the incident. When it has an `employee_id` but no `asset_id`, API 1 returns all of that employee's assets, including their statuses. A single match is linked automatically; with multiple matches, the incident is saved without choosing an asset, and the full asset list is returned. Provide `asset_id` when the incident should be linked to one specific asset. Asset lookup failures return a clear HTTP error. If the integration is not configured, the existing standalone incident workflow remains available and the create response reports `integration_not_configured`.

The linked asset or employee asset list is returned with the create response and can be retrieved again at `GET /incidents/{incident_id}/with-asset`. API 1 handles missing assets, timeouts, connection failures, upstream errors, and invalid responses explicitly.

The workbench's Asset API key field is optional when using the server-side `ASSET_API_KEY`. A key entered there is stored only in that browser tab's session storage and sent to API 1 in the `X-Asset-API-Key` header for asset-dependent requests. API 1 forwards it to the configured Asset API as `X-API-Key`; it is not saved in the incident database. The shared launcher stores the key in the Asset Service `.env` file and both APIs load that same file. Use this UI only on a trusted local network or over HTTPS.

In the Incident API terminal, set the Asset API URL and, if you prefer server-side configuration, the same key used by the Asset API before starting Uvicorn:

```powershell
$env:ASSET_API_BASE_URL = "http://localhost:8001"
$env:ASSET_API_KEY = "<same key configured on the Asset API>"
python -m uvicorn app.main:app --reload
```

Keep the key private and never commit it. Environment variables set in one PowerShell window do not carry over to another.

## Test

```powershell
cd incident_management_api
python -m pytest -q
```
