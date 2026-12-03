from http import HTTPStatus

import pytest
from fastapi import HTTPException

from app.modules.stock.materials import services
from app.modules.stock.materials.schemas import MaterialUpdate
from tests.stock.helpers import material_data

pytestmark = pytest.mark.anyio


async def test_duplicate_material_code_is_a_conflict(session):
    await services.create_material(session, material_data())

    with pytest.raises(HTTPException) as error:
        await services.create_material(session, material_data())

    assert error.value.status_code == HTTPStatus.CONFLICT


async def test_update_material_keeps_its_own_code(session):
    material = await services.create_material(session, material_data())

    updated = await services.update_material(
        session, material.code, MaterialUpdate(code='100', name='Cordão')
    )

    assert updated.name == 'Cordão'


async def test_update_material_code_must_stay_unique(session):
    await services.create_material(session, material_data())
    await services.create_material(session, material_data(code='200'))

    with pytest.raises(HTTPException) as error:
        await services.update_material(
            session, '200', MaterialUpdate(code='100')
        )

    assert error.value.status_code == HTTPStatus.CONFLICT


async def test_unknown_material_is_not_found(session):
    with pytest.raises(HTTPException) as error:
        await services.delete_material(session, '999')

    assert error.value.status_code == HTTPStatus.NOT_FOUND
