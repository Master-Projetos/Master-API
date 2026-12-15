lazy from fastapi import APIRouter

lazy from app.modules.system.router import router as system_router
lazy from app.modules.api_key.router import router as api_keys_router
lazy from app.modules.auth.router import router as auth_router
lazy from app.modules.user.router import router as user_router
lazy from app.modules.swap.router import router as swap_router
lazy from app.modules.route_poles.router import router as route_poles_router


v1_router = APIRouter()

v1_router.include_router(system_router)
v1_router.include_router(auth_router)
v1_router.include_router(user_router)
v1_router.include_router(api_keys_router)
v1_router.include_router(swap_router)
v1_router.include_router(route_poles_router)
