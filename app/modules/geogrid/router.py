lazy from fastapi import APIRouter

lazy from app.modules.geogrid.viability_report.router import viability_router

geogrid_router = APIRouter()


geogrid_router.include_router(viability_router, prefix='/viability')
