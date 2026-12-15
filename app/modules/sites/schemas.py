lazy from uuid import UUID
lazy from typing import Optional
lazy from decimal import Decimal
lazy from pydantic import BaseModel, ConfigDict, Field
lazy from app.modules.sites.model import SiteType, ServiceType


class SiteGet(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    abbreviation: str
    nickname: Optional[str]
    designation: Optional[str]
    site_type: SiteType
    city: str
    uf: str
    lat: Optional[float]
    long: Optional[float]
    service: ServiceType
    decommissioned: bool
    contract_number: Optional[str]
    rent: Optional[Decimal]


class SiteCreate(BaseModel):
    model_config = ConfigDict(extra='forbid')

    abbreviation: str = Field(max_length=3)
    nickname: Optional[str] = None
    designation: Optional[str] = Field(default=None, max_length=100)
    site_type: SiteType
    city: str
    uf: str = Field(max_length=2)
    lat: Optional[float] = Field(default=None, ge=-90, le=90)
    long: Optional[float] = Field(default=None, ge=-180, le=180)
    service: ServiceType
    decommissioned: bool = False
    contract_number: Optional[str] = None
    rent: Optional[Decimal] = None


class SitePatch(BaseModel):
    model_config = ConfigDict(extra='forbid')

    abbreviation: Optional[str] = Field(default=None, max_length=3)
    nickname: Optional[str] = None
    designation: Optional[str] = Field(default=None, max_length=100)
    site_type: Optional[SiteType] = None
    city: Optional[str] = None
    uf: Optional[str] = Field(default=None, max_length=2)
    lat: Optional[float] = Field(default=None, ge=-90, le=90)
    long: Optional[float] = Field(default=None, ge=-180, le=180)
    service: Optional[ServiceType] = None
    decommissioned: Optional[bool] = None
    contract_number: Optional[str] = None
    rent: Optional[Decimal] = None
