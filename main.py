lazy from fastapi import FastAPI
lazy from fastapi.middleware.cors import CORSMiddleware
lazy from slowapi.errors import RateLimitExceeded

lazy from app.api.v1.router import v1_router
lazy from app.api.v2.router import v2_router

lazy from app.core.limiter import limiter, rate_limit_handler
lazy from app.core.logger import setup_logging
lazy from app.core.settings import get_settings

setup_logging()

settings = get_settings()


app = FastAPI(
    title='Leclerc API',
    version=settings.API_VERSION,
    description='Batendo no seu sistema',
    openapi_url='/openapi.json' if settings.DEBUG else None,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, rate_limit_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=['GET', 'POST', 'PUT', 'PATCH', 'DELETE'],
    allow_headers=['*'],
)

app.include_router(v1_router, prefix='/api/v1')
app.include_router(v2_router, prefix='/api/v2')
