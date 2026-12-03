from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI

from app.api.v2.modules.stock import router as stock_module
from app.api.v2.modules.stock.materials import router as materials_module
from app.core.database import get_session

pytestmark = pytest.mark.anyio

MATERIAL = {
    'code': '100',
    'name': 'Cabo óptico',
    'unit': 'mt',
    'minimum_quantity': 10,
    'value': '1.5',
}
ROOT = 'https://testserver/api/v2/stock'
MATERIALS = 'https://testserver/api/v2/stock/materials'
LAVRAS = 'RD01/RD-B2B-CARRIERLAVRAS'
BALANCE = 12


@pytest.fixture
async def client(session_factory):
    app = FastAPI()
    app.include_router(stock_module.stock_router, prefix='/api/v2/stock')
    app.include_router(
        materials_module.materials_router, prefix='/api/v2/stock/materials'
    )

    async def test_session():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = test_session
    for scope in (
        stock_module.read_scope,
        stock_module.write_scope,
        materials_module.read_scope,
        materials_module.write_scope,
    ):
        app.dependency_overrides[scope.dependency] = lambda: None

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url=ROOT) as client:
        yield client


async def test_stock_lifecycle(client):
    response = await client.post(MATERIALS, json=MATERIAL)
    assert response.status_code == httpx.codes.CREATED
    code = response.json()['code']

    response = await client.get(MATERIALS)
    assert [material['code'] for material in response.json()] == [code]

    response = await client.post(
        ROOT, json={'material_code': code, 'group': LAVRAS, 'quantity': 5}
    )
    assert response.status_code == httpx.codes.CREATED
    stock_id = response.json()['id']
    assert response.json()['material_code'] == code

    response = await client.get(ROOT, params={'material_code': code})
    assert [stock['id'] for stock in response.json()] == [stock_id]

    response = await client.patch(f'/{stock_id}', json={'quantity': BALANCE})
    assert response.json()['quantity'] == BALANCE

    response = await client.get('/levels', params={'group': LAVRAS})
    [level] = response.json()
    assert level['site'] == 'LAV'
    assert level['balance'] == BALANCE
    assert level['alert']
    assert not level['critical_alert']

    response = await client.delete(f'{MATERIALS}/{code}')
    assert response.status_code == httpx.codes.NO_CONTENT
    assert (await client.get(ROOT)).json() == []


async def test_errors(client):
    await client.post(MATERIALS, json=MATERIAL)

    response = await client.post(MATERIALS, json=MATERIAL)
    assert response.status_code == httpx.codes.CONFLICT

    response = await client.get(f'{MATERIALS}/999')
    assert response.status_code == httpx.codes.NOT_FOUND

    response = await client.post(
        MATERIALS, json={**MATERIAL, 'code': '2', 'minimum_quantity': -1}
    )
    assert response.status_code == httpx.codes.UNPROCESSABLE_ENTITY

    response = await client.get(f'/{uuid4()}')
    assert response.status_code == httpx.codes.NOT_FOUND

    response = await client.post(
        ROOT, json={'material_code': '999', 'group': LAVRAS}
    )
    assert response.status_code == httpx.codes.NOT_FOUND
