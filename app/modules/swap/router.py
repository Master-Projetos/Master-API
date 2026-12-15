lazy import logging
lazy from typing import Annotated

lazy from fastapi import APIRouter, HTTPException, Query, Request, Security

lazy from app.modules.swap.schemas import SwapList
lazy from app.core.constants import SWAP_SECTIONS
lazy from app.core.limiter import limiter
lazy from app.core.api_key import require_scope
lazy from app.modules.api_key.model import Scope
lazy from app.modules.swap.common import to_records
lazy from app.modules.swap.services_v5 import load_sections

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix='/swap',
    tags=['Swap'],
    dependencies=[Security(require_scope(Scope.SWAP_READ))],
)


@router.get('', response_model=SwapList)
@limiter.limit('30/minute')
def read_swaps(
    request: Request,
    section: Annotated[
        list[str] | None,
        Query(description=f'One or more of {SWAP_SECTIONS}. Default: all'),
    ] = None,
):
    sections = list(dict.fromkeys(section)) if section else SWAP_SECTIONS

    unknown = set(sections) - set(SWAP_SECTIONS)
    if unknown:
        raise HTTPException(
            status_code=422,
            detail=f'Unknown sections {sorted(unknown)}, use {SWAP_SECTIONS}',
        )

    try:
        df = load_sections(sections)
    except Exception:
        logger.exception('failed to load the swap v5 spreadsheet')
        raise HTTPException(
            status_code=502, detail='Could not load the swap spreadsheet'
        )

    return {'items': to_records(df)}
