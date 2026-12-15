lazy from uuid import UUID

lazy from fastapi import APIRouter, Security

lazy from app.core.database import SessionDep
lazy from app.core.api_key import require_scope
lazy from app.modules.api_key.model import Scope
lazy from app.modules.stock import services
lazy from app.modules.stock.model import Group
lazy from app.modules.stock.schemas import (
    StockCreate,
    StockGet,
    StockLevel,
    StockUpdate,
)

read_scope = Security(require_scope(Scope.STOCK_READ))
write_scope = Security(require_scope(Scope.STOCK_WRITE))

stock_router = APIRouter(dependencies=[read_scope])


@stock_router.get('/levels', response_model=list[StockLevel])
async def read_stock_levels(session: SessionDep, group: Group | None = None):
    return await services.get_stock_levels(session, group)


@stock_router.get('', response_model=list[StockGet])
async def read_stocks(
    session: SessionDep,
    group: Group | None = None,
    material_code: str | None = None,
):
    return await services.get_stocks(session, group, material_code)


@stock_router.get('/{stock_id:uuid}', response_model=StockGet)
async def read_stock(stock_id: UUID, session: SessionDep):
    return await services.get_stock_by_id(session, stock_id)


@stock_router.post(
    '', response_model=StockGet, status_code=201, dependencies=[write_scope]
)
async def create_stock(stock: StockCreate, session: SessionDep):
    return await services.create_stock(session, stock)


@stock_router.patch(
    '/{stock_id:uuid}', response_model=StockGet, dependencies=[write_scope]
)
async def update_stock(
    stock_id: UUID, stock: StockUpdate, session: SessionDep
):
    return await services.update_stock(session, stock_id, stock)


@stock_router.delete(
    '/{stock_id:uuid}', status_code=204, dependencies=[write_scope]
)
async def delete_stock(stock_id: UUID, session: SessionDep):
    await services.delete_stock(session, stock_id)
