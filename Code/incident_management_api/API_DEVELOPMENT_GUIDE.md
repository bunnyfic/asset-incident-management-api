# API 1 Development Guide

This guide explains the files in this project and the order to follow when learning or rebuilding an API.

## 1. Folder overview

```text
incident_management_api/
|-- app/
|   |-- __init__.py
|   |-- main.py
|   |-- database.py
|   |-- schemas.py
|   |-- routes/
|   |   |-- __init__.py
|   |   `-- incidents.py
|   `-- services/
|       |-- __init__.py
|       `-- asset_client.py
|-- tests/
|   `-- test_incidents.py
|-- .env.example
|-- requirements.txt
|-- README.md
|-- API_DEVELOPMENT_GUIDE.md
`-- incidents.db
```

## 2. What each file does

### `app/main.py`

Creates the FastAPI application, initializes the database at startup, defines the health endpoint, and registers the incident routes.

Important concepts:

- `FastAPI(...)` creates the application.
- `@app.get("/")` creates a GET endpoint.
- `/docs` is the Swagger UI generated automatically.
- `app.include_router(...)` connects route modules to the main application.

### `app/database.py`

Contains all SQLite database operations. This project uses a clean data-access module instead of SQLAlchemy.

Important concepts:

- `CREATE TABLE` creates the `incidents` table.
- `INSERT` creates a record.
- `SELECT` reads records.
- `UPDATE` changes a record.
- `row_factory = sqlite3.Row` lets the code convert database rows into dictionaries.
- `INCIDENT_DB_PATH` allows the database location to be changed through an environment variable.

This file is useful for understanding that routes should not contain raw SQL. Routes call database functions, and database functions handle storage details.

### `app/schemas.py`

Defines request and response structures using Pydantic.

Important concepts:

- `IncidentCreate` validates POST request data.
- `StatusUpdate` validates PATCH request data.
- `IncidentResponse` controls the structure of incident responses.
- `employee_id` is optional and is returned as `null` when omitted.
- `Literal["Low", "Medium", "High"]` restricts priorities.
- `Literal["Open", "In Progress", "Resolved"]` restricts statuses.
- A field without `Optional` is required.
- Field validators reject invalid email addresses or blank strings.
- Pydantic usually returns HTTP 422 for validation failures.

Never rely only on frontend validation. API validation is the backend's final protection.

### `app/routes/incidents.py`

Contains every Incident Management endpoint and connects HTTP operations to Pydantic models and database functions.

Endpoints:

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | Check that the API is running |
| POST | `/incidents` | Create an incident |
| GET | `/incidents` | List incidents |
| GET | `/incidents/{incident_id}` | Retrieve one incident |
| PATCH | `/incidents/{incident_id}/status` | Change the status |
| GET | `/incidents/{incident_id}/with-asset` | Add configured Asset API data |

Important concepts:

- `APIRouter(prefix="/incidents")` adds `/incidents` to endpoint paths.
- `@router.post(...)` handles POST requests.
- `payload: IncidentCreate` tells FastAPI to validate the JSON body.
- `status_code=201` identifies successful creation.
- `HTTPException(status_code=404, ...)` reports missing incidents.
- `generate_incident_id()` creates an ID such as `INC-A1B2C3D4`.

This file belongs in the route layer, not the database layer.

### `app/services/asset_client.py`

Calls API 2 through HTTPX. It is isolated here so Asset API communication does not clutter incident routes.

Important concepts:

- `ASSET_API_BASE_URL` identifies API 2.
- `ASSET_API_PATH_TEMPLATE` defaults to the Asset API endpoint `/api/v1/assets/{asset_id}`.
- `ASSET_API_TIMEOUT_SECONDS` prevents an unbounded wait.
- The workbench may supply an `X-Asset-API-Key` per request; when absent, the configured `ASSET_API_KEY` is used.
- `get_assets_for_employee()` calls `/api/v1/assets/employee/{employee_id}` when an incident has an employee but no asset ID.
- `httpx.TimeoutException` handles slow responses.
- `httpx.RequestError` handles connection failures.
- HTTP 404 means the asset was not found.
- HTTP errors and invalid JSON are converted into clear integration statuses.

The Asset API requires `X-API-Key`; API 1 reads its key from `ASSET_API_KEY`. During incident creation, a configured integration verifies the requested asset or fetches all assets assigned to the employee, including their statuses. A single employee asset is linked automatically; if there are multiple, the incident is stored without selecting one and the response includes the full list.

The browser workbench is served at `/dashboard`. It sends workbench-entered Asset API keys only on asset-dependent requests, using `X-Asset-API-Key`; the Incident API forwards the key to API 2 and does not store it in incident records.

### `tests/test_incidents.py`

Tests API behavior without starting a separate server process.

Important concepts:

- `TestClient` sends HTTP requests to the FastAPI app.
- Fixtures create an isolated temporary SQLite database.
- Tests verify status codes and JSON responses.
- A test should cover behavior, not implementation details.
- Tests catch regressions after code changes.

### `requirements.txt`

Lists Python packages used by the project:

- FastAPI builds the API.
- Uvicorn runs the ASGI server.
- HTTPX calls API 2.
- pytest runs automated tests.

Do not place the project inside a package's own environment. Use a virtual environment.

### `.env.example`

Shows environment variables that the application can read.

- `INCIDENT_DB_PATH` chooses the SQLite file location.
- `ASSET_API_BASE_URL` configures API 2.
- `ASSET_API_PATH_TEMPLATE` documents the endpoint contract.
- `ASSET_API_TIMEOUT_SECONDS` configures HTTPX timeout.
- `ASSET_API_KEY` supplies the shared key in the `X-API-Key` header.

An actual `.env` file is not loaded automatically unless application code or a process manager loads it. The example file must never contain real passwords, API keys, or other secrets.

### `README.md`

Contains setup, run, integration, and test instructions.

### `incidents.db`

The SQLite database created by the application. It persists incident records after server restarts.

Do not delete this file if you need to preserve existing incidents.

## 3. Recommended order for developing an API

Follow this order for this project or for a new REST API:

### Step 1: Define the requirements

Before coding, write down:

- Resource name, such as `incident`
- Required fields
- Optional fields
- Allowed enum values
- Endpoints
- HTTP methods
- Success status codes
- Error status codes

For this project, the resource is an incident and the allowed priorities and statuses are fixed.

### Step 2: Create the project structure

Create the virtual environment and install dependencies. Add:

```text
app/
app/routes/
app/services/
tests/
requirements.txt
README.md
```

Keep infrastructure, validation, route, and external-service code in separate modules.

### Step 3: Define Pydantic schemas

Write `schemas.py` before writing endpoints.

Start with:

1. Create-request model
2. Status-update model
3. Response model

The create model should validate every field supplied by the caller. The response model should describe what the API sends back.

### Step 4: Create the database

Write `database.py` next.

Start with:

1. Database connection
2. Table creation
3. Create operation
4. List operation
5. Get one operation
6. Update operation

Test persistence with an SQLite viewer or by restarting the server and retrieving the incident again.

### Step 5: Create the FastAPI application

Write `main.py`:

1. Create the FastAPI app.
2. Initialize the database.
3. Add the health endpoint.
4. Register route modules.

At this stage, run the server and open `/docs`.

### Step 6: Add routes one at a time

Develop routes in this order:

1. Health check
2. POST create incident
3. GET list incidents
4. GET incident by ID
5. PATCH update status
6. GET incident with asset details

After each route:

- Add a working Swagger example.
- Test the success case.
- Test the failure case.
- Verify the response JSON and status code.

### Step 7: Add external API integration last

Create `asset_client.py` after the incident API works independently.

Add and test each case:

1. Integration not configured
2. Asset API available
3. Asset not found
4. Timeout
5. Connection failure
6. Invalid HTTP or JSON response

Do not wait for API 2 before implementing and testing API 1.

### Step 8: Write tests

Add tests after each behavior is stable:

1. Health endpoint
2. Create valid incident
3. Missing required field
4. Invalid email
5. Invalid priority
6. List incidents
7. Retrieve known and unknown incidents
8. Update status
9. Integration unavailable

Use temporary databases in tests so tests do not modify real incident records.

### Step 9: Prepare documentation and Postman

Finish with:

- README setup and run commands
- Environment variable example
- Swagger validation
- Postman collection
- Example success and failure requests

## 4. Request-to-response flow

For example, creating an incident follows this flow:

```text
Postman or Swagger UI
  -> HTTP POST /incidents
  -> IncidentCreate Pydantic validation
  -> incidents route
  -> HTTPX asset lookup (when asset_id or employee_id is supplied and configured)
  -> generate incident ID and set status
  -> database.create_incident()
  -> SQLite incidents table
  -> HTTP 201 response with the linked asset
```

For listing an incident:

```text
HTTP GET
  -> route
  -> database function
  -> SQLite query
  -> Pydantic response model
  -> JSON array
```

For API 2 integration:

```text
Get stored incident
  -> find asset_id
  -> asset_client
  -> HTTPX request
  -> API 2 JSON response
  -> integration status
  -> incident plus asset JSON
```

## 5. HTTP status codes

Use a status code based on the operation result:

| Code | Meaning | Use |
|---|---|---|
| 200 | OK | Successful read or update |
| 201 | Created | New incident created |
| 404 | Not found | Incident or asset does not exist |
| 422 | Unprocessable content | Invalid JSON data or Pydantic validation failure |
| 500 | Internal server error | Unexpected server-side failure |

Do not use 404 for invalid request fields. Use 422 for validation failures.

## 6. Important API rules

- Validate all external input.
- Return clear JSON error messages.
- Use one naming style consistently.
- Separate routes, schemas, database code, and external services.
- Keep secrets and URLs in environment variables.
- Set HTTP timeouts.
- Do not expose database internals.
- Handle missing records explicitly.
- Use SQLite for this prototype, not for a large concurrent production database.
- Use ISO 8601 strings for timestamps.
- Keep API 1 independent when API 2 is unavailable.
- Never hard-code API 2's final endpoint if it is not agreed.

## 7. How to run and test

Run the API:

```powershell
cd incident_management_api
..\venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Open:

- Swagger UI: `http://localhost:8000/docs`
- Health endpoint: `http://localhost:8000/`

Run tests:

```powershell
cd incident_management_api
..\venv\Scripts\python.exe -m pytest -q
```

## 8. What to learn first

Priority order for a student presentation:

1. HTTP methods and status codes
2. JSON request and response formats
3. Pydantic validation
4. FastAPI route functions
5. SQLite create, read, update operations
6. Path parameters and request bodies
7. HTTPX and third-party API calls
8. pytest and TestClient
9. Environment variables
10. Separation of routes, database, schemas, and services
