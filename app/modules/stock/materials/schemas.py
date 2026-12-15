from decimal import Decimal

lazy from pydantic import BaseModel, ConfigDict, Field

lazy from app.modules.stock.materials.model import Category, Unit


class MaterialBase(BaseModel):
    code: str = Field(min_length=1, max_length=20)
    name: str = Field(min_length=1, max_length=255)
    unit: Unit
    category: Category | None = None
    minimum_quantity: int = Field(default=0, ge=0)


class MaterialCreate(MaterialBase):
    pass


class MaterialUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=1, max_length=20)
    name: str | None = Field(default=None, min_length=1, max_length=255)
    unit: Unit | None = None
    category: Category | None = None
    minimum_quantity: int | None = Field(default=None, ge=0)


class MaterialGet(MaterialBase):
    model_config = ConfigDict(from_attributes=True)
