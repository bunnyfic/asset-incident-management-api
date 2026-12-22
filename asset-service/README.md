# Asset Management API

A FastAPI service that maintains an IT asset register. It uses SQLite by default and supports MySQL through PyMySQL.

## Setup

From the project directory, install the pinned dependencies into the existing virtual environment:

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Run the API

From the Asset Service project folder, run the launcher to generate one key and start both APIs. Keep the key private.

```powershell
.\run-integrated.ps1
```

The launcher saves the key and Asset API URL in the ignored `.env` file, then starts the Asset API on port `8001` and Incident API on port `8000` in separate windows. It applies the same environment variables to both processes, so the Incident API can forward the key without entering it again in its workbench. If either API is already running, the launcher verifies and reuses it instead of starting a duplicate. Enter the key printed by the launcher in the Asset dashboard and select **Connect**. Do not copy the key into source files or commit `.env`.

The API listens on port `8001`. Interactive documentation is at [http://localhost:8001/docs](http://localhost:8001/docs); use its **Authorize** control and enter the API key to try protected endpoints. The public health endpoint is [http://localhost:8001/api/v1/health](http://localhost:8001/api/v1/health). All asset routes and the activity feed require the configured `X-API-Key`. If `ASSET_API_KEY` is unset, protected endpoints fail closed with `503`.

The operations dashboard is at [http://127.0.0.1:8001/dashboard](http://127.0.0.1:8001/dashboard). Enter the generated key and select **Connect**. The dashboard loads the persistent asset register from `/api/v1/assets`, and activity from `/api/v1/activity`; its own read and management requests are omitted from the communication feed. Use **Register asset** to create a record or **Manage** to update its assignment, lifecycle status, model, serial number, or location. Search and filter the register by status and location. The collapsible **Open tickets** sidebar shows open and in-progress incidents linked to assets; select a ticket to view its details and jump to the related asset. The Asset API reads these incidents from the Incident API through `/api/v1/incidents/open`. `INCIDENT_API_BASE_URL` defaults to `http://127.0.0.1:8000`; to use another host, set this environment variable before launching the Asset API. If that service is unavailable, asset management remains usable and the sidebar explains the issue. The dashboard shows friendly success/error messages and keeps complete API responses available for inspection. The shared API key is kept in the current browser tab's session storage. Calls from the Incident API are labeled **Incident Management API** and can be filtered from other API traffic; expand a call to inspect its request and response JSON, status code, and duration. The activity feed contains up to 50 recent API requests in memory, including JSON request/response bodies up to 8 KB each; it is lost on restart and is not written to the database.

The dashboard page itself is public, but asset and activity data require the shared API key. The key is sent over plain HTTP, so do not expose this port to the public internet or use an untrusted network; use a VPN or HTTPS reverse proxy for traffic outside a trusted LAN.

For a different computer on the same trusted network, use the asset server computer's private IPv4 address instead of `localhost` (find it with `ipconfig`), for example `http://192.168.1.25:8001`. Allow inbound port `8001` on the private Windows Firewall profile if prompted. The API key is sent over plain HTTP, so do not expose this port to the public internet or use an untrusted network; use a VPN or HTTPS reverse proxy for traffic outside a trusted LAN.

## Run tests

```powershell
.\venv\Scripts\python.exe -m pytest -q
```

Tests use a separate in-memory SQLite database and do not write to `asset.db`.

## Synthetic data and Postman

The local SQLite database is populated with 60 synthetic assets (`AST1001`–`AST1060`) across all four statuses. Their repeatable source data is [postman/synthetic_assets.json](./postman/synthetic_assets.json).

To use either Postman collection, import the JSON file, set its `baseUrl` (use the private IP when Postman is on another computer), and set its `apiKey` collection variable to the same value as `ASSET_API_KEY`. The key is intentionally not included in the exported collection. To verify the data, run [postman/Asset_API.postman_collection.json](./postman/Asset_API.postman_collection.json). To create the fixture in a fresh database through Postman, import [postman/Synthetic_Assets.postman_collection.json](./postman/Synthetic_Assets.postman_collection.json), open Collection Runner, select `synthetic_assets.json` as the data file, and run all 60 iterations. Existing IDs produce documented `409` duplicate responses rather than duplicate records.

## MySQL

Create a database named `asset_db`, then set the connection string in PowerShell before starting the server:

```powershell
$env:DATABASE_URL = "mysql+pymysql://user:pass@localhost:3306/asset_db"
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8001
```

Unset the variable to use the default `sqlite:///./asset.db`.

## Endpoints

All asset endpoints use the `/api/v1/assets` prefix. Query filters are exact matches; `device_type` and `location` comparisons are case-insensitive.

| Method | Path | Description | Success |
| --- | --- | --- | --- |
| `POST` | `/api/v1/assets` | Register an asset | `201` |
| `GET` | `/api/v1/assets` | List assets; optional `status`, `device_type`, `location`, `skip`, and `limit` | `200` |
| `GET` | `/api/v1/assets/synthetic` | Read synthetic fixture assets from `postman/synthetic_assets.json` | `200` |
| `GET` | `/api/v1/assets/employee/{employee_id}` | List assets assigned to an employee | `200` |
| `GET` | `/api/v1/assets/{asset_id}` | Get one asset | `200` |
| `PUT` | `/api/v1/assets/{asset_id}` | Partially update an asset | `200` |
| `PATCH` | `/api/v1/assets/{asset_id}` | Partially update an asset | `200` |
| `GET` | `/api/v1/incidents/open` | Proxy open and in-progress incidents linked to assets from the Incident API | `200` |
| `GET` | `/api/v1/health` | Health check | `200` |
| `GET` | `/dashboard` | Local operations dashboard | `200` |
| `GET` | `/api/v1/activity` | Recent in-memory API request/response activity; requires `X-API-Key` | `200` |

All `/api/v1/assets` routes, `/api/v1/incidents/open`, and `/api/v1/activity` require the `X-API-Key` request header. Health remains public. API key failures return `401`; protected endpoints return `503` when no `ASSET_API_KEY` is configured on the server. The dashboard uses these same protected endpoints; there are no unauthenticated data routes.

Asset statuses are `Assigned`, `Available`, `Under Maintenance`, and `Retired`. An omitted status defaults to `Assigned` when an employee is provided and `Available` otherwise. Moving an asset to `Available` or `Retired` automatically clears its employee assignment unless an employee is explicitly included (which is rejected by the assignment rules).

## Incident API integration contract

The Asset API is the HTTP server for asset data; the Incident API calls it and must not read the Asset API database directly. Set the Incident API's asset-service base URL to `http://localhost:8001` only when both services run on the same machine. On separate computers, use the Asset API computer's private IP address and ensure port `8001` is reachable. The Incident API must send `X-API-Key` with the same secret configured as `ASSET_API_KEY` on the Asset API.

The employee lookup returns an array because an employee can have more than one assigned asset:

```http
GET /api/v1/assets/employee/EMP101
X-API-Key: <shared-secret>
```

The single-asset lookup returns the same asset object:

```http
GET /api/v1/assets/AST501
X-API-Key: <shared-secret>
```

Example response (`200`):

```json
{
  "asset_id": "AST501",
  "employee_id": "EMP101",
  "device_type": "Laptop",
  "manufacturer_model": "Dell Latitude 5420",
  "serial_number": "DL-5420-001",
  "location": "Floor 2",
  "status": "Assigned"
}
```

Use the API's actual field names `device_type` and `manufacturer_model` (rather than the proposal's shorthand `device` and `model`). The employee lookup wraps this object in a JSON array. Both responses include `asset_id`, which the Incident API can store as the stable link to its incident.

For an authorized repair workflow, the Incident API can request a status change:

```http
PATCH /api/v1/assets/AST501
Content-Type: application/json
X-API-Key: <shared-secret>

{"status": "Under Maintenance"}
```

The response is the updated asset object (`200`). A missing asset returns `404`; an employee with no matching assets also returns `404`; invalid fields or status/assignment combinations return `422`. The Incident API must read the key from its own secret/environment configuration and send it as `X-API-Key`; never place the shared secret in source code or commit it. The API key does not encrypt traffic, so use a trusted LAN or VPN, or put HTTPS in front of the service for traffic over untrusted networks.

## Example

Create an assigned asset:

```json
{
  "asset_id": "AST501",
  "employee_id": "EMP101",
  "device_type": "Laptop",
  "manufacturer_model": "Dell Latitude 5420",
  "serial_number": "DL-5420-001",
  "location": "Floor 2"
}
```

Successful response (`201`):

```json
{
  "asset_id": "AST501",
  "employee_id": "EMP101",
  "device_type": "Laptop",
  "manufacturer_model": "Dell Latitude 5420",
  "serial_number": "DL-5420-001",
  "location": "Floor 2",
  "status": "Assigned"
}
```

