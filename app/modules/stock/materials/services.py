lazy from fastapi import HTTPException
lazy from sqlalchemy import select
lazy from sqlalchemy.ext.asyncio import AsyncSession

lazy from app.modules.stock.materials.model import Material
lazy from app.modules.stock.materials.schemas import (
    MaterialCreate,
    MaterialUpdate,
)


async def _ensure_unique_code(session: AsyncSession, code: str) -> None:
    if await session.scalar(select(Material.id).where(Material.code == code)):
        raise HTTPException(
            status_code=409, detail='Material code already exists'
        )


async def get_materials(session: AsyncSession) -> list[Material]:
    materials = await session.scalars(select(Material).order_by(Material.code))
    return list(materials.all())


async def get_material_by_code(session: AsyncSession, code: str) -> Material:
    material = await session.scalar(
        select(Material).where(Material.code == code)
    )
    if material is None:
        raise HTTPException(status_code=404, detail='Material not found')

    return material


async def create_material(
    session: AsyncSession, material_data: MaterialCreate
) -> Material:
    await _ensure_unique_code(session, material_data.code)

    material = Material(**material_data.model_dump())
    session.add(material)
    await session.commit()
    await session.refresh(material)

    return material


async def update_material(
    session: AsyncSession, code: str, material_data: MaterialUpdate
) -> Material:
    material = await get_material_by_code(session, code)

    changes = material_data.model_dump(exclude_unset=True)
    new_code = changes.get('code')
    if new_code is not None and new_code != material.code:
        await _ensure_unique_code(session, new_code)

    for field_name, field_value in changes.items():
        setattr(material, field_name, field_value)

    await session.commit()
    await session.refresh(material)

    return material


async def delete_material(session: AsyncSession, code: str) -> None:
    material = await get_material_by_code(session, code)

    await session.delete(material)
    await session.commit()
