from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import activity_events, app


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    monkeypatch.setenv("ASSET_API_KEY", "test-asset-api-key")
    activity_events.clear()
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    test_session_local = sessionmaker(
        bind=test_engine, autoflush=False, autocommit=False, class_=Session
    )
    monkeypatch.setattr("app.main.engine", test_engine)
    Base.metadata.create_all(bind=test_engine)

    def override_get_db() -> Generator[Session, None, None]:
        db = test_session_local()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(
            app, headers={"X-API-Key": "test-asset-api-key"}
        ) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        activity_events.clear()
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()


def asset_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "asset_id": "AST501",
        "employee_id": "EMP101",
        "device_type": "Laptop",
        "manufacturer_model": "Dell Latitude 5420",
        "serial_number": "DL-5420-001",
        "location": "Floor 2",
    }
    payload.update(overrides)
    return payload
