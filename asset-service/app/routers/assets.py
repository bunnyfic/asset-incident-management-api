import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import crud, schemas
from ..database import get_db
from ..security import require_api_key

SYNTHETIC_ASSETS_FILE = (
    Path(__file__).resolve().parent.parent.parent
    / "postman"
    / "synthetic_assets.json"
)

router = APIRouter(
    prefix="/api/v1/assets",
    tags=["Assets"],
    dependencies=[Depends(require_api_key)],
)


@router.post("", response_model=schemas.AssetResponse, status_code=201)
def create_asset(
    payload: schemas.AssetCreate, db: Session = Depends(get_db)
) -> schemas.AssetResponse:
    if crud.get_asset(db, payload.asset_id):
        raise HTTPException(
            status_code=409, detail=f"Asset {payload.asset_id} already exists"
        )
    if crud.get_by_serial(db, payload.serial_number):
        raise HTTPException(
            status_code=409,
            detail=f"Serial number {payload.serial_number} is already registered",
        )
    try:
        return crud.create_asset(db, payload)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="Asset ID or serial number is already registered"
        ) from exc


@router.get("", response_model=list[schemas.AssetResponse])
def list_assets(
    status: schemas.AssetStatus | None = None,
    device_type: str | None = None,
    location: str | None = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[schemas.AssetResponse]:
    return crud.list_assets(db, status, device_type, location, skip, limit)


@router.get("/synthetic", response_model=list[schemas.AssetResponse])
def list_synthetic_assets(
    limit: int = Query(default=500, ge=1, le=500),
) -> list[schemas.AssetResponse]:
    with SYNTHETIC_ASSETS_FILE.open(encoding="utf-8") as source:
        records = json.load(source)
    return [
        schemas.AssetResponse.model_validate(record)
        for record in records[:limit]
    ]


@router.get("/employee/{employee_id}", response_model=list[schemas.AssetResponse])
def get_assets_for_employee(
    employee_id: str, db: Session = Depends(get_db)
) -> list[schemas.AssetResponse]:
    assets = crud.get_by_employee(db, employee_id)
    if not assets:
        raise HTTPException(
            status_code=404, detail=f"No assets assigned to employee {employee_id}"
        )
    return assets


@router.get("/{asset_id}", response_model=schemas.AssetResponse)
def get_asset(
    asset_id: str, db: Session = Depends(get_db)
) -> schemas.AssetResponse:
    asset = crud.get_asset(db, asset_id)
    if not asset:
        raise HTTPException(
            status_code=404, detail=f"Asset {asset_id} not found"
        )
    return asset


@router.put("/{asset_id}", response_model=schemas.AssetResponse)
@router.patch("/{asset_id}", response_model=schemas.AssetResponse)
def update_asset(
    asset_id: str, payload: schemas.AssetUpdate, db: Session = Depends(get_db)
) -> schemas.AssetResponse:
    asset = crud.get_asset(db, asset_id)
    if not asset:
        raise HTTPException(
            status_code=404, detail=f"Asset {asset_id} not found"
        )

    changes = payload.model_dump(exclude_unset=True)
    for field in ("device_type", "manufacturer_model", "serial_number", "status"):
        if field in changes and changes[field] is None:
            raise HTTPException(status_code=422, detail=f"{field} cannot be null")

    serial_number = changes.get("serial_number")
    if (
        serial_number is not None
        and serial_number != asset.serial_number
        and crud.get_by_serial(db, str(serial_number))
    ):
        raise HTTPException(
            status_code=409,
            detail=f"Serial number {serial_number} is already registered",
        )

    try:
        return crud.update_asset(db, asset, changes)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="Serial number is already registered"
        ) from exc
