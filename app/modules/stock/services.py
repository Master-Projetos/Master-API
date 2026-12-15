lazy import math
lazy from decimal import Decimal
lazy from uuid import UUID

lazy from fastapi import HTTPException
lazy from sqlalchemy import func, select
lazy from sqlalchemy.ext.asyncio import AsyncSession
lazy from sqlalchemy.orm import contains_eager

lazy from app.modules.stock.materials.model import Material
lazy from app.modules.stock.materials.services import get_material_by_code
lazy from app.modules.stock.model import GROUP_LABELS, Group, Stock
lazy from app.modules.stock.schemas import StockCreate, StockUpdate

SAFE_STOCK_MARGIN = Decimal('0.3')


def _stocks_with_material():
    return (
        select(Stock)
        .join(Stock.material)
        .options(contains_eager(Stock.material))
        .order_by(Material.code, Stock.group)
    )


async def get_stocks(
    session: AsyncSession,
    group: Group | None = None,
    material_code: str | None = None,
) -> list[Stock]:
    query = _stocks_with_material()
    if group is not None:
        query = query.where(Stock.group == group)
    if material_code is not None:
        query = query.where(Material.code == material_code)

    stocks = await session.scalars(query)
    return list(stocks.all())


async def get_stock_by_id(session: AsyncSession, stock_id: UUID) -> Stock:
    stock = await session.scalar(
        _stocks_with_material().where(Stock.id == stock_id)
    )
    if stock is None:
        raise HTTPException(status_code=404, detail='Stock not found')

    return stock


async def create_stock(
    session: AsyncSession, stock_data: StockCreate
) -> Stock:
    material = await get_material_by_code(session, stock_data.material_code)

    duplicate = await session.scalar(
        select(Stock.id).where(
            Stock.material_id == material.id,
            Stock.group == stock_data.group,
        )
    )
    if duplicate is not None:
        raise HTTPException(
            status_code=409,
            detail='Stock already exists for this material and group',
        )

    stock = Stock(
        material=material,
        group=stock_data.group,
        quantity=stock_data.quantity,
    )
    session.add(stock)
    await session.commit()

    return stock


async def update_stock(
    session: AsyncSession, stock_id: UUID, stock_data: StockUpdate
) -> Stock:
    stock = await get_stock_by_id(session, stock_id)
    stock.quantity = stock_data.quantity

    await session.commit()

    return stock


async def delete_stock(session: AsyncSession, stock_id: UUID) -> None:
    stock = await get_stock_by_id(session, stock_id)

    await session.delete(stock)
    await session.commit()


def get_safe_stock(minimum_quantity: int) -> int:
    return math.ceil(minimum_quantity * (1 + SAFE_STOCK_MARGIN))


async def get_stock_levels(
    session: AsyncSession, group: Group | None = None
) -> list[dict]:

    query = _stocks_with_material()
    if group is not None:
        query = query.where(Stock.group == group)

    stocks = (await session.scalars(query)).all()

    totals = dict(
        (
            await session.execute(
                select(Stock.material_id, func.sum(Stock.quantity)).group_by(
                    Stock.material_id
                )
            )
        ).all()
    )

    levels = []
    for stock in stocks:
        material = stock.material
        safe_stock = get_safe_stock(material.minimum_quantity)
        levels.append({
            'stock_id': stock.id,
            'site': GROUP_LABELS[stock.group],
            'group': stock.group,
            'code': material.code,
            'name': material.name,
            'unit': material.unit,
            'category': material.category,
            'min_stock': material.minimum_quantity,
            'safe_stock': safe_stock,
            'balance': stock.quantity,
            'alert': (
                stock.quantity < safe_stock
                or stock.quantity == material.minimum_quantity
            ),
            'critical_alert': stock.quantity < material.minimum_quantity,
            'total': totals[material.id],
        })

    return levels
