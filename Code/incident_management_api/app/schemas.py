import re
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


Priority = Literal["Low", "Medium", "High"]
IncidentStatus = Literal["Open", "In Progress", "Resolved"]
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class IncidentCreate(BaseModel):
    employee_name: str = Field(min_length=1)
    employee_id: Optional[str] = None
    employee_email: str
    description: str = Field(min_length=1)
    priority: Priority
    asset_id: Optional[str] = None

    @field_validator("employee_name", "description")
    @classmethod
    def must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("value must not be blank")
        return value

    @field_validator("employee_id")
    @classmethod
    def normalize_employee_id(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        value = value.strip()
        return value or None

    @field_validator("employee_email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        value = value.strip()
        if not EMAIL_PATTERN.match(value):
            raise ValueError("must be a valid email address")
        return value

    @field_validator("asset_id")
    @classmethod
    def validate_asset_id(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        value = value.strip()
        return value or None


class StatusUpdate(BaseModel):
    status: IncidentStatus


class IncidentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    incident_id: str
    employee_name: str
    employee_id: Optional[str] = None
    employee_email: str
    description: str
    priority: Priority
    status: IncidentStatus
    asset_id: Optional[str] = None
    created_at: str
