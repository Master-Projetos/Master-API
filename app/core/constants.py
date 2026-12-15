lazy from app.core.settings import get_settings

settings = get_settings()

SWAP_V5_SHEET_URL = settings.SWAP_V5_SHEET_URL


VIABILIDADE_SHEET_URL = settings.VIABILIDADE_SHEET_URL


SWAP_SECTIONS = [
    'colocation',
    'dark-fiber',
    'trunk',
    'transport',
    'to-define',
    'lambdas',
    'capacity',
    'lan-to-lan',
    'last_mille',
    'switch_port',
    'link_ip',
]
