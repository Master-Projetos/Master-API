lazy from fastapi import APIRouter

lazy from app.modules.b2b.router import b2b_router
lazy from app.modules.clients.router import clients_router
lazy from app.modules.geogrid.router import geogrid_router
lazy from app.modules.stock.materials.router import materials_router
lazy from app.modules.poles.carriers.router import carriers_router
lazy from app.modules.poles.licensed_poles.router import (
    licensed_poles_router,
)
lazy from app.modules.poles.projects.router import projects_router
lazy from app.modules.restock_schedules.router import restock_router
lazy from app.modules.stock.router import stock_router
lazy from app.modules.sites.router import site_router

v2_router = APIRouter()


v2_router.include_router(restock_router, prefix='/restock', tags=['restock'])
v2_router.include_router(
    licensed_poles_router, prefix='/poles/licensed', tags=['licensed_poles']
)
v2_router.include_router(
    carriers_router, prefix='/poles/carriers', tags=['carriers']
)
v2_router.include_router(
    projects_router, prefix='/poles/projects', tags=['projects']
)
v2_router.include_router(clients_router, prefix='/clients', tags=['clients'])

v2_router.include_router(geogrid_router, prefix='/geogrid', tags=['geogrid'])
v2_router.include_router(b2b_router, prefix='/b2b', tags=['b2b'])
v2_router.include_router(stock_router, prefix='/stock', tags=['stock'])
v2_router.include_router(
    materials_router, prefix='/stock/materials', tags=['materials']
)
v2_router.include_router(
    site_router, prefix='/sites', tags=['sites']
)