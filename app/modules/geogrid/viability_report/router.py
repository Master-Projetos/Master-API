lazy from fastapi import APIRouter, Security

lazy from app.core.database import SessionDep
lazy from app.core.api_key import require_scope
lazy from app.modules.api_key.model import Scope
lazy from app.modules.geogrid.viability.services import (
    sync_viability_record,
    fetch_viability_record,
)

viability_router = APIRouter(
    dependencies=[Security(require_scope(Scope.GEOGRID_READ))]
)


@viability_router.get('')
async def get_viability_record(session: SessionDep):
    return {'records': await fetch_viability_record(session)}


@viability_router.post(
    '/sync', dependencies=[Security(require_scope(Scope.GEOGRID_WRITE))]
)
async def sync_viability(session: SessionDep):
    return {'inserted': await sync_viability_record(session)}
