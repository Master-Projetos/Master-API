lazy from http import HTTPStatus
lazy from uuid import UUID

lazy from fastapi import APIRouter, HTTPException, Security

lazy from app.modules.b2b.schemas import B2bCreate, B2bUpdate
lazy from app.core.database import SessionDep
lazy from app.core.api_key import require_scope
lazy from app.modules.api_key.model import Scope
lazy from app.modules.b2b import services

b2b_router = APIRouter(dependencies=[Security(require_scope(Scope.B2B_READ))])


@b2b_router.get('')
async def list_b2b_reports(session: SessionDep):
    return {'records': await services.fetch_b2b_report(session)}


@b2b_router.post('', dependencies=[Security(require_scope(Scope.B2B_WRITE))])
async def create_b2b_report(b2b_data: B2bCreate, session: SessionDep):
    try:
        return await services.create_b2b_report(session, b2b_data)
    except ValueError as error:
        raise HTTPException(status_code=HTTPStatus.CONFLICT, detail=str(error))


@b2b_router.patch(
    '/{b2b_id}', dependencies=[Security(require_scope(Scope.B2B_WRITE))]
)
async def update_b2b_report(
    session: SessionDep, b2b_data: B2bUpdate, b2b_id: UUID
):
    try:
        return await services.update_b2b_report(
            session=session, b2b_data=b2b_data, report_id=b2b_id
        )
    except ValueError as error:
        raise HTTPException(status_code=HTTPStatus.CONFLICT, detail=str(error))


@b2b_router.delete(
    '/{b2b_id}', dependencies=[Security(require_scope(Scope.B2B_WRITE))]
)
async def delete_b2b_report(session: SessionDep, b2b_id: UUID):
    return await services.delete_b2b_report(session, b2b_id)
