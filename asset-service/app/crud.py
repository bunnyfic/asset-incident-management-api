from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models, schemas


def get_asset(db: Session, asset_id: str) -> models.Asset | None:
    return db.get(models.Asset, asset_id)


def get_by_serial(db: Session, serial_number: str) -> models.Asset | None:
    return db.scalar(select(models.Asset).where(models.Asset.serial_number == serial_number))


def get_by_employee(db: Session, employee_id: str) -> list[models.Asset]:
    stmt = select(models.Asset).where(models.Asset.employee_id == employee_id)
    return list(db.scalars(stmt.order_by(models.Asset.asset_id)))


def list_assets(
    db: Session,
    status: schemas.AssetStatus | None = None,
    device_type: str | None = None,
    location: str | None = None,
    skip: int = 0,
    limit: int = 100,
) -> list[models.Asset]:
    stmt = select(models.Asset)
    if status:
        stmt = stmt.where(models.Asset.status == status.value)
    if device_type:
        stmt = stmt.where(models.Asset.device_type.ilike(device_type))
    if location:
        stmt = stmt.where(models.Asset.location.ilike(location))
    stmt = stmt.order_by(models.Asset.asset_id).offset(skip).limit(limit)
    return list(db.scalars(stmt))


def create_asset(db: Session, data: schemas.AssetCreate) -> models.Asset:
    asset = models.Asset(**data.model_dump())
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return asset


def update_asset(
    db: Session, asset: models.Asset, changes: dict[str, object]
) -> models.Asset:
    new_status = changes.get("status", asset.status)

    if (
        "status" in changes
        and "employee_id" not in changes
        and new_status in ("Available", "Retired")
    ):
        changes["employee_id"] = None

    new_employee = changes.get("employee_id", asset.employee_id)
    schemas.check_rules(str(new_status), new_employee)  # Raises ValueError on invalid rules.

    for field, value in changes.items():
        setattr(asset, field, value)
    db.commit()
    db.refresh(asset)
    return asset