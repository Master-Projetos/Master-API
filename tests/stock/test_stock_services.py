from http import HTTPStatus

import pytest
from fastapi import HTTPException

from app.modules.stock import services
from app.modules.stock.materials import services as material_services
from app.modules.stock.model import Group
from app.modules.stock.schemas import StockCreate, StockUpdate
from tests.stock.helpers import material_data

pytestmark = pytest.mark.anyio

SAFE_STOCK = 13
LAVRAS_BALANCE = 12


async def add_stock(session, material, group, quantity):
    return await services.create_stock(
        session,
        StockCreate(
            material_code=material.code, group=group, quantity=quantity
        ),
    )


async def test_stock_needs_an_existing_material(session):
    with pytest.raises(HTTPException) as error:
        await services.create_stock(
            session, StockCreate(material_code='999', group=Group.LAVRAS)
        )

    assert error.value.status_code == HTTPStatus.NOT_FOUND


async def test_duplicate_stock_group_is_a_conflict(session):
    material = await material_services.create_material(
        session, material_data()
    )
    await add_stock(session, material, Group.LAVRAS, 5)

    with pytest.raises(HTTPException) as error:
        await add_stock(session, material, Group.LAVRAS, 3)

    assert error.value.status_code == HTTPStatus.CONFLICT


async def test_delete_material_removes_its_stocks(session):
    material = await material_services.create_material(
        session, material_data()
    )
    await add_stock(session, material, Group.LAVRAS, 5)

    await material_services.delete_material(session, material.code)

    assert await services.get_stocks(session) == []


@pytest.mark.parametrize(
    ('minimum', 'safe'), [(0, 0), (10, 13), (7, 10), (70, 91)]
)
def test_safe_stock_rounds_up_the_margin(minimum, safe):
    assert services.get_safe_stock(minimum) == safe


async def test_stock_levels_alerts_and_total(session):
    material = await material_services.create_material(
        session, material_data()
    )
    await add_stock(session, material, Group.DIVINOPOLIS, 20)
    await add_stock(session, material, Group.LAVRAS, LAVRAS_BALANCE)
    unai = await add_stock(session, material, Group.UNAI, 10)
    await add_stock(session, material, Group.MOC, 9)

    levels = {
        level['site']: level
        for level in await services.get_stock_levels(session)
    }

    assert {
        site: (level['alert'], level['critical_alert'])
        for site, level in levels.items()
    } == {
        'CD': (False, False),
        'LAV': (True, False),
        'UNI': (True, False),
        'MCL': (True, True),
    }
    assert levels['CD']['safe_stock'] == SAFE_STOCK
    assert levels['CD']['total'] == sum(
        level['balance'] for level in levels.values()
    )

    await services.update_stock(session, unai.id, StockUpdate(quantity=0))
    [lavras] = await services.get_stock_levels(session, Group.LAVRAS)

    assert lavras['balance'] == LAVRAS_BALANCE
    assert (
        lavras['total']
        == sum(level['balance'] for level in levels.values())
        - levels['UNI']['balance']
    )
