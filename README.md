# Asset & Incident Management Console

A focused ITSM demonstration built with FastAPI, SQLite, and lightweight HTML dashboards. It combines an asset configuration management service with an incident management service and models BMC Helix-style operations workflows.

## Solution overview

| Service | Port | Responsibility |
| --- | ---: | --- |
| Asset Management API | `8001` | Configuration items, asset lifecycle, assignments, and API activity |
| Incident Management API | `8000` | Incident records, priorities, status updates, and asset correlation |

```text
Browser
   |
   +--> Asset Dashboard / Asset Management API (:8001)
   |        |
   |        +--> Configuration Items
   |        +--> Asset Health
   |        +--> Incident API communication
   |
   +--> Incident Workbench / Incident Management API (:8000)
            |
            +--> Incident lifecycle
            +--> Asset API lookup
```

## Console features

- Configuration Item register with search and lifecycle filters
- Asset Health score derived from assigned, available, maintenance, and retired states
- Asset assignment, location, model, serial number, and lifecycle management
- Incident creation, search, filtering, status updates, and asset correlation
- API communications view with request, response, status, and timing details
- Open incident sidebar that links directly to the related asset
- Shared API-key authentication for protected service routes

## Project structure

```text
asset-service/
|-- asset-service/                 # Asset Management API
|   |-- app/
|   |   |-- routers/
|   |   |-- static/
|   |   |-- main.py
|   |   `-- models.py
|   |-- postman/
|   |-- tests/
|   `-- run-integrated.ps1
`-- Code/
    `-- incident_management_api/    # Incident Management API
        |-- app/
        |   |-- routes/
        |   |-- services/
        |   `-- static/
        |-- tests/
        `-- postman/
```

## Quick start

Create the asset service virtual environment, install dependencies, and launch both APIs:

```powershell
cd asset-service
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
cd ..\Code\incident_management_api
..\\asset-service\venv\Scripts\python.exe -m pip install -r requirements.txt
cd ..\..\asset-service
.\run-integrated.ps1
```

Open:

- Asset console: http://127.0.0.1:8001/dashboard
- Incident workbench: http://127.0.0.1:8000/dashboard
- Asset Swagger UI: http://127.0.0.1:8001/docs
- Incident Swagger UI: http://127.0.0.1:8000/docs

The launcher generates a shared API key, stores it in the ignored `.env` file, and starts both services.

## Configuration

Copy or reference the environment examples instead of committing secrets:

```text
asset-service/.env
Code/incident_management_api/.env
```

Example asset service variables:

```dotenv
ASSET_API_KEY=<generated-secret>
ASSET_API_BASE_URL=http://127.0.0.1:8001
INCIDENT_API_BASE_URL=http://127.0.0.1:8000
```

Example incident service variables:

```dotenv
ASSET_API_BASE_URL=http://127.0.0.1:8001
ASSET_API_PATH_TEMPLATE=/api/v1/assets/{asset_id}
ASSET_API_TIMEOUT_SECONDS=5
ASSET_API_KEY=<same-generated-secret>
```

## Tests

```powershell
cd asset-service
.\venv\Scripts\python.exe -m pytest -q

cd ..\Code\incident_management_api
..\\asset-service\venv\Scripts\python.exe -m pytest -q
```

Tests use isolated databases and do not overwrite local runtime database files.

## Security

- Never commit API keys or `.env` files.
- Use HTTPS or a trusted private network for non-local deployments.
- Rotate the shared API key if it is exposed.
- Synthetic data is intended for local demonstration and testing.
