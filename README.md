# Asset & Incident Management Console

A focused ITSM demonstration built with FastAPI, SQLite, and lightweight HTML dashboards. It combines an asset configuration management service with an incident management service and models BMC Helix-style operations workflows.

## Technology stack

<p>
  <img src="https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white" alt="SQLite">
  <img src="https://img.shields.io/badge/SQLAlchemy-D71F00?style=for-the-badge&logo=sqlalchemy&logoColor=white" alt="SQLAlchemy">
  <img src="https://img.shields.io/badge/HTML5-E34F26?style=for-the-badge&logo=html5&logoColor=white" alt="HTML5">
  <img src="https://img.shields.io/badge/CSS3-1572B6?style=for-the-badge&logo=css3&logoColor=white" alt="CSS3">
  <img src="https://img.shields.io/badge/JavaScript-F7DF1E?style=for-the-badge&logo=javascript&logoColor=black" alt="JavaScript">
  <img src="https://img.shields.io/badge/Postman-FF6C37?style=for-the-badge&logo=postman&logoColor=white" alt="Postman">
</p>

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

## Screenshots

### Asset Configuration & Health Dashboard

<img width="1920" height="1020" alt="image" src="https://github.com/user-attachments/assets/c910319b-75d6-46e3-bae9-2380f2b427f6" />
<img width="1920" height="1020" alt="image" src="https://github.com/user-attachments/assets/6d033d3e-be45-48d8-9410-3441a9fcc724" />


The Asset Console provides a complete Configuration Item register, lifecycle status distribution, fleet health score, open incident side panel, asset editing, search, filtering, and API communication details.

### Incident Management Workbench

<img width="1920" height="1020" alt="image" src="https://github.com/user-attachments/assets/71168bf9-e676-4498-a40d-420b5ff29871" />


The Incident Workbench provides status and priority summaries, incident creation, linked asset lookups, plain-language API responses, and raw response inspection.

### Incident Console

<img width="1920" height="1020" alt="image" src="https://github.com/user-attachments/assets/598baffc-e5c5-4fd0-b1eb-e0ea21bd10d4" />


The Incident Console supports employee and asset search, status and priority filters, incident details, asset lookup actions, and lifecycle status updates.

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
