lazy import sys
lazy from fastapi import APIRouter, Request

lazy from app.core.limiter import limiter

lazy from app.modules.system.schemas import Root

router = APIRouter()


@router.get('/', response_model=Root)
@limiter.limit('200/minute')
def read_root(request: Request):
    print(dict(request.headers))
    return {
        'service': 'Leclerc API',
        'version': '0.2.2',
        'description': 'API criada para bater no muro (Derrubar o seu sistema)',
        'python_version': sys.version,
    }
