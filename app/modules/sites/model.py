lazy import enum
lazy from decimal import Decimal
lazy from typing import Optional
lazy from sqlalchemy import String, Numeric, Enum
lazy from sqlalchemy.orm import Mapped, mapped_column

lazy from app.core.database import Base


class SiteType(str, enum.Enum):
    POP = 'POP'
    TOWER = 'TOWER'
    POP_TOWER = 'POP_TOWER'


class ServiceType(str, enum.Enum):
    FIBER = 'FIBER'
    HYBRID = 'HYBRID'
    RADIO = 'RADIO'


class SiteModel(Base):
    __tablename__ = 'sites'

    abbreviation: Mapped[str] = mapped_column(String(3), unique=True)
    nickname: Mapped[Optional[str]]
    designation: Mapped[Optional[str]] = mapped_column(String(100))
    site_type: Mapped[SiteType] = mapped_column(
        Enum(SiteType, name='site_type'), index=True
    )
    city: Mapped[str] = mapped_column(index=True)
    uf: Mapped[str] = mapped_column(String(2), index=True)
    lat: Mapped[Optional[float]]
    long: Mapped[Optional[float]]
    service: Mapped[ServiceType] = mapped_column(
        Enum(ServiceType, name='service_type'), index=True
    )
    decommissioned: Mapped[bool] = mapped_column(default=False)
    contract_number: Mapped[Optional[str]]
    rent: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2))
