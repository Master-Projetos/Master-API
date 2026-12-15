lazy from fastapi import Request
lazy from fastapi.responses import JSONResponse
lazy from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
lazy from slowapi.util import get_remote_address


def get_rate_limit_key(request: Request) -> str:
    # Authenticated requests are limited per API key, the rest per IP
    client = getattr(request.state, 'client', None)
    return client or get_remote_address(request)


async def rate_limit_handler(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=429,
        content={'detail': 'Too Many Requests. Try again later.'},
        headers={'Retry-After': '10'},
    )


limiter = Limiter(key_func=get_rate_limit_key)
