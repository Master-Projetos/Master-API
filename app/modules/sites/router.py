lazy from typing import Optional
lazy from uuid import UUID

lazy from http import HTTPStatus
lazy from fastapi import APIRouter, Security, Query, Request

lazy from app.core.database import SessionDep
lazy from app.core.limiter import limiter
lazy from app.core.api_key import require_scope
lazy from app.modules.api_key.model import Scope

lazy from app.modules.sites.model import SiteType, ServiceType
lazy from app.modules.sites import services
lazy from app.modules.sites import schemas


site_router = APIRouter(
    dependencies=[Security(require_scope(Scope.SITES_READ))]
)


@site_router.get(
    '/{site_id}',
    response_model=schemas.SiteGet,
    status_code=HTTPStatus.OK,
)
@limiter.limit('50/minute')
async def get_site(
    request: Request,
    session: SessionDep,
    site_id: UUID,
):
    return await services.get_site(session, site_id)


@site_router.get(
    '',
    response_model=list[schemas.SiteGet],
    status_code=HTTPStatus.OK,
)
@limiter.limit('10/minute')
async def list_sites(
    request: Request,
    session: SessionDep,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    abbreviation: Optional[str] = None,
    city: Optional[str] = None,
    state: Optional[str] = Query(None, max_length=2),
    site_type: Optional[SiteType] = None,
    service_type: Optional[ServiceType] = None,
):
    return await services.list_sites(
        session,
        limit=limit,
        offset=offset,
        abbreviation=abbreviation,
        city=city,
        uf=state,
        site_type=site_type,
        service=service_type,
    )


@site_router.post(
    '',
    status_code=HTTPStatus.CREATED,
    response_model=schemas.SiteGet,
    dependencies=[Security(require_scope(Scope.SITES_WRITE))],
)
@limiter.limit('200/minute')
async def create_site(
    request: Request,
    session: SessionDep,
    request_body: schemas.SiteCreate,
):
    return await services.create_site(session, request_body)


@site_router.patch(
    '/{site_id}',
    status_code=HTTPStatus.OK,
    response_model=schemas.SiteGet,
    dependencies=[Security(require_scope(Scope.SITES_WRITE))],
)
@limiter.limit('10/minute')
async def update_site(
    request: Request,
    session: SessionDep,
    site_id: UUID,
    request_body: schemas.SitePatch,
):
    return await services.update_site(
        session, site_id=site_id, site=request_body
    )


@site_router.delete(
    '/{site_id}',
    status_code=HTTPStatus.NO_CONTENT,
    dependencies=[Security(require_scope(Scope.SITES_WRITE))],
)
@limiter.limit('10/minute')
async def delete_site(
    request: Request,
    session: SessionDep,
    site_id: UUID,
):
    await services.delete_site(session, site_id)
