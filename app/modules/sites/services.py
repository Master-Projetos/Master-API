lazy from uuid import UUID
lazy from collections.abc import Sequence
lazy from fastapi import HTTPException
lazy from http import HTTPStatus

lazy from sqlalchemy import select
lazy from sqlalchemy.exc import IntegrityError
lazy from sqlalchemy.ext.asyncio import AsyncSession

lazy from app.modules.sites.model import SiteModel, ServiceType, SiteType
lazy from app.modules.sites.schemas import SiteCreate, SitePatch


async def get_site(
    db: AsyncSession, site_id: UUID
) -> SiteModel:
    result = await db.get(SiteModel, site_id)

    if result is None:
        raise HTTPException(
            HTTPStatus.NOT_FOUND,
            detail='Site not found',
        )
    return result


async def list_sites(
    db: AsyncSession,
    limit: int = 100,
    offset: int = 0,
    abbreviation: str | None = None,
    city: str | None = None,
    uf: str | None = None,
    site_type: SiteType | None = None,
    service: ServiceType | None = None,
) -> Sequence[SiteModel]:
    query = select(SiteModel)

    if abbreviation:
        query = query.where(SiteModel.abbreviation == abbreviation.upper())
    if city:
        query = query.where(SiteModel.city == city.upper())
    if uf:
        query = query.where(SiteModel.uf == uf.upper())
    if site_type:
        query = query.where(SiteModel.site_type == site_type)
    if service:
        query = query.where(SiteModel.service == service)

    result = await db.scalars(
        query.order_by(SiteModel.abbreviation).limit(limit).offset(offset)
    )
    return result.all()


async def create_site(db: AsyncSession, site: SiteCreate) -> SiteModel:
    if await db.scalar(
        select(SiteModel).where(SiteModel.abbreviation == site.abbreviation)
    ):
        raise HTTPException(
            status_code=HTTPStatus.CONFLICT,
            detail='Site abbreviation already exists',
        )

    new_site = SiteModel(**site.model_dump())
    db.add(new_site)

    try:
        await db.commit()

    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            HTTPStatus.CONFLICT, detail='Site abbreviation already exists'
        )

    await db.refresh(new_site)
    return new_site


async def update_site(
    db: AsyncSession, site: SitePatch, site_id: UUID
) -> SiteModel:

    updated_site = await db.get(SiteModel, site_id)

    if updated_site is None:
        raise HTTPException(
            status_code=HTTPStatus.NOT_FOUND,
            detail='Site not found',
        )

    changes = site.model_dump(exclude_unset=True)

    for field_name, field_value in changes.items():
        setattr(updated_site, field_name, field_value)

    try:
        await db.commit()

    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            HTTPStatus.CONFLICT, detail='Site abbreviation already exists'
        )

    await db.refresh(updated_site)
    return updated_site


async def delete_site(db: AsyncSession, site_id: UUID) -> None:
    site = await db.get(SiteModel, site_id)

    if site is None:
        raise HTTPException(
            status_code=HTTPStatus.NOT_FOUND,
            detail='Site not found',
        )

    await db.delete(site)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            HTTPStatus.CONFLICT,
            detail='Site has linked records and cannot be deleted',
        )
