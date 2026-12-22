import json
import time
from collections import deque
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, Query, Request
from fastapi.responses import FileResponse, RedirectResponse, Response
from starlette.middleware.base import RequestResponseEndpoint

from . import models
from .database import Base, engine
from .routers import assets, incidents
from .security import require_api_key

MAX_ACTIVITY_EVENTS = 50
MAX_CAPTURE_BYTES = 8_192
DASHBOARD_FILE = Path(__file__).parent / "static" / "dashboard.html"
activity_events: deque[dict[str, object]] = deque(maxlen=MAX_ACTIVITY_EVENTS)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Asset Management API",
    version="1.0.0",
    lifespan=lifespan,
)
app.include_router(assets.router)
app.include_router(incidents.router)


def parse_json_payload(body: bytes, content_type: str) -> object | None:
    if "application/json" not in content_type.lower():
        return None
    if len(body) > MAX_CAPTURE_BYTES:
        return {"notice": "Payload omitted because it exceeds 8 KB."}
    try:
        return json.loads(body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return {"notice": "Payload could not be decoded as JSON."}


@app.middleware("http")
async def record_api_activity(
    request: Request, call_next: RequestResponseEndpoint
) -> Response:
    is_api_request = (
        request.url.path.startswith("/api/v1/")
        and request.url.path != "/api/v1/activity"
    )
    should_record = (
        is_api_request
        and request.headers.get("x-api-dashboard") != "asset-dashboard"
    )
    started_at = time.perf_counter()
    request_payload: object | None = None

    if should_record and "application/json" in request.headers.get(
        "content-type", ""
    ).lower():
        content_length = request.headers.get("content-length")
        if content_length_within_limit(content_length):
            request_payload = parse_json_payload(
                await request.body(), request.headers.get("content-type", "")
            )
        else:
            request_payload = {"notice": "Payload omitted because it exceeds 8 KB."}

    response = await call_next(request)
    response_payload: object | None = None
    if should_record and "application/json" in response.headers.get(
        "content-type", ""
    ).lower():
        content_length = response.headers.get("content-length")
        if content_length_within_limit(content_length):
            response_body = b"".join(
                [chunk async for chunk in response.body_iterator]
            )
            response.body_iterator = replay_body(response_body)
            response_payload = parse_json_payload(
                response_body, response.headers.get("content-type", "")
            )
        else:
            response_payload = {"notice": "Response omitted because it exceeds 8 KB."}

    if should_record:
        source = (
            "Incident Management API"
            if request.headers.get("x-api-source") == "incident-management-api"
            else "API client"
        )
        activity_events.append(
            {
                "timestamp": datetime.now(timezone.utc)
                .isoformat(timespec="milliseconds")
                .replace("+00:00", "Z"),
                "source": source,
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": round((time.perf_counter() - started_at) * 1000, 1),
                "request_body": request_payload,
                "response_body": response_payload,
            }
        )
    return response


async def replay_body(body: bytes) -> AsyncIterator[bytes]:
    yield body


def content_length_within_limit(content_length: str | None) -> bool:
    if content_length is None:
        return False
    try:
        return 0 <= int(content_length) <= MAX_CAPTURE_BYTES
    except ValueError:
        return False


@app.get("/", include_in_schema=False)
def dashboard_redirect() -> RedirectResponse:
    return RedirectResponse(url="/dashboard")


@app.get("/dashboard", include_in_schema=False)
def dashboard() -> FileResponse:
    return FileResponse(DASHBOARD_FILE, media_type="text/html")


@app.get("/api/v1/activity", include_in_schema=False)
def recent_activity(
    limit: int = Query(default=20, ge=1, le=MAX_ACTIVITY_EVENTS),
    _: None = Depends(require_api_key),
) -> list[dict[str, object]]:
    return list(reversed(activity_events))[:limit]


@app.get("/api/v1/health", tags=["Health"])
def health() -> dict[str, str]:
    return {"status": "ok"}