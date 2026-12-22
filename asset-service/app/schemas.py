from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class AssetStatus(str, Enum):
    ASSIGNED = "Assigned"
    AVAILABLE = "Available"
    UNDER_MAINTENANCE = "Under Maintenance"
    RETIRED = "Retired"


def check_rules(status: str, employee_id: str | None) -> None:
    """Validate that an asset's assignment agrees with its status."""
    if status == AssetStatus.ASSIGNED.value and not employee_id:
        raise ValueError("An Assigned asset must have an employee_id")
    if status in (AssetStatus.AVAILABLE.value, AssetStatus.RETIRED.value) and employee_id:
        raise ValueError(f"A {status} asset cannot have an employee_id")


class AssetCreate(BaseModel):
    model_config = ConfigDict(use_enum_values=True, str_strip_whitespace=True)

    asset_id: str = Field(pattern=r"^AST\d+$", max_length=20, examples=["AST501"])
    employee_id: str | None = Field(
        default=None, pattern=r"^EMP\d+$", max_length=20, examples=["EMP101"]
    )
    device_type: str = Field(min_length=1, max_length=50, examples=["Laptop"])
    manufacturer_model: str = Field(
        min_length=1, max_length=100, examples=["Dell Latitude 5420"]
    )
    serial_number: str = Field(min_length=1, max_length=100, examples=["DL-5420-001"])
    location: str | None = Field(default=None, max_length=100, examples=["Floor 2"])
    status: AssetStatus | None = None

    @model_validator(mode="after")
    def apply_defaults_and_rules(self) -> "AssetCreate":
        if self.status is None:
            self.status = (
                AssetStatus.ASSIGNED.value
                if self.employee_id
                else AssetStatus.AVAILABLE.value
            )
        check_rules(self.status, self.employee_id)
        return self


class AssetUpdate(BaseModel):
    """Accept only provided fields so callers can make partial updates."""

    model_config = ConfigDict(
        use_enum_values=True, str_strip_whitespace=True, extra="forbid"
    )

    employee_id: str | None = Field(default=None, pattern=r"^EMP\d+$", max_length=20)
    device_type: str | None = Field(default=None, min_length=1, max_length=50)
    manufacturer_model: str | None = Field(default=None, min_length=1, max_length=100)
    serial_number: str | None = Field(default=None, min_length=1, max_length=100)
    location: str | None = Field(default=None, max_length=100)
    status: AssetStatus | None = None


class AssetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, use_enum_values=True)

    asset_id: str
    employee_id: str | None
    device_type: str
    manufacturer_model: str
    serial_number: str
    location: str | None
    status: AssetStatus


class LinkedIncident(BaseModel):
    model_config = ConfigDict(extra="ignore")

    incident_id: str
    asset_id: str
    employee_name: str
    employee_id: str | None = None
    description: str
    priority: Literal["Low", "Medium", "High"]
    status: Literal["Open", "In Progress"]
    created_at: str
