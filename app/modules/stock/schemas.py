lazy from uuid import UUID

lazy from pydantic import AliasPath, BaseModel, ConfigDict, Field

lazy from app.modules.stock.materials.model import Category, Unit
lazy from app.modules.stock.model import Group


class StockCreate(BaseModel):
    material_code: str = Field(min_length=1, max_length=20)
    group: Group
    quantity: int = Field(default=0, ge=0)


class StockUpdate(BaseModel):
    quantity: int = Field(ge=0)


class StockGet(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    material_code: str = Field(validation_alias=AliasPath('material', 'code'))
    group: Group
    quantity: int


class StockLevel(BaseModel):
    stock_id: UUID
    site: str
    group: Group
    code: str
    name: str
    unit: Unit
    category: Category | None
    min_stock: int
    safe_stock: int
    balance: int
    alert: bool
    critical_alert: bool
    total: int
