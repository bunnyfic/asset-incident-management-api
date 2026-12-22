from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


class Asset(Base):
    __tablename__ = "assets"

    asset_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    employee_id: Mapped[str | None] = mapped_column(String(20), nullable=True, index=True)
    device_type: Mapped[str] = mapped_column(String(50), nullable=False)
    manufacturer_model: Mapped[str] = mapped_column(String(100), nullable=False)
    serial_number: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    location: Mapped[str | None] = mapped_column(String(100), nullable=True)
    status: Mapped[str] = mapped_column(
        String(30), default="Available", nullable=False
    )