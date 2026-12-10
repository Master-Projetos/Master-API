lazy from fastapi import APIRouter, Security

lazy from app.core.database import SessionDep
lazy from app.core.api_key import require_scope
lazy from app.modules.api_key.model import Scope
lazy from app.modules.stock.materials import services
lazy from app.modules.stock.materials.schemas import (
    MaterialCreate,
    MaterialGet,
    MaterialUpdate,
)

read_scope = Security(require_scope(Scope.STOCK_READ))
write_scope = Security(require_scope(Scope.STOCK_WRITE))

materials_router = APIRouter(dependencies=[read_scope])


@materials_router.get('', response_model=list[MaterialGet])
async def read_materials(session: SessionDep):
    return await services.get_materials(session)


@materials_router.get('/{code}', response_model=MaterialGet)
async def read_material(code: str, session: SessionDep):
    return await services.get_material_by_code(session, code)


@materials_router.post(
    '', response_model=MaterialGet, status_code=201, dependencies=[write_scope]
)
async def create_material(material: MaterialCreate, session: SessionDep):
    return await services.create_material(session, material)


@materials_router.patch(
    '/{code}', response_model=MaterialGet, dependencies=[write_scope]
)
async def update_material(
    code: str, material: MaterialUpdate, session: SessionDep
):
    return await services.update_material(session, code, material)


@materials_router.delete(
    '/{code}', status_code=204, dependencies=[write_scope]
)
async def delete_material(code: str, session: SessionDep):
    await services.delete_material(session, code)
