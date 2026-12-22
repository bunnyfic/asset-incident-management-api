from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse

from app.database import init_db
from app.routes.incidents import router as incidents_router

WORKBENCH_FILE = Path(__file__).parent / "static" / "workbench.html"


app = FastAPI(
    title="IT Incident Management API",
    version="1.0.0",
    description="API 1 - creates and manages IT incidents.",
)


@app.on_event("startup")
def on_startup() -> None:
    init_db()


@app.get("/", tags=["Health"])
def health_check() -> dict:
    return {"message": "IT Incident Management API is running"}


@app.get("/dashboard", include_in_schema=False)
def dashboard() -> FileResponse:
    return FileResponse(WORKBENCH_FILE, media_type="text/html")


app.include_router(incidents_router)
