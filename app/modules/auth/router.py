lazy import logging
lazy from http import HTTPStatus
from time import time
lazy from typing import Annotated

lazy import redis.asyncio as redis

lazy from fastapi import APIRouter, Depends, HTTPException, Request
lazy from fastapi.security import OAuth2PasswordRequestForm
lazy from slowapi.util import get_remote_address

lazy from app.core.settings import get_settings
lazy from app.core.limiter import limiter
lazy from app.core.database import SessionDep
lazy from app.core.auth import (
    authenticate_user_service,
    create_access_token,
)


REDIS_URL = get_settings().REDIS_URL
MAX_FAILED_ATTEMPTS = 5
BASE_LOCK_SECONDS = 30
MAX_LOCK_SECONDS = 3600

logger = logging.getLogger('auth')
router = APIRouter(prefix='/auth', tags=['auth'])

failed_logins = {}
redis_client = redis.from_url(REDIS_URL, decode_responses=True)


@router.post('/token')
@limiter.limit('10/minute')
async def login_for_access_token(
    request: Request,
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    session: SessionDep,
):
    client_ip = get_remote_address(request)
    email = form_data.username.lower()
    lock_key = f'login_lock:{email}'
    failures_key = f'login_lock:{email}'

    seconds_left = await redis_client.ttl(lock_key)
    if seconds_left > 0:
        logger.warning(
            'Blocked login attempt:: email=%s ip=%s', email, client_ip
        )

        raise HTTPException(
            status_code=HTTPStatus.TOO_MANY_REQUESTS,
            detail='Too many attempts. Try again later.',
            headers={'Retry-After': str(seconds_left)},
        )

    user = await authenticate_user_service(
        session, email=form_data.username, password=form_data.password
    )

    if not user:
        failures = await redis_client.incr(failures_key)
        await redis_client.expire(failures_key, MAX_LOCK_SECONDS)

        if failures >= MAX_FAILED_ATTEMPTS:
            extra_failures = failures - MAX_FAILED_ATTEMPTS
            lock_seconds = min(
                BASE_LOCK_SECONDS * 2**extra_failures, MAX_LOCK_SECONDS
            )
            await redis_client.set(lock_key, 1, ex=lock_seconds)

        logger.warning('Failed login: email=%s ip=%s', email, client_ip)
        raise HTTPException(
            status_code=HTTPStatus.UNAUTHORIZED,
            detail='Incorrect email or password',
            headers={'WWW-Authenticate': 'Bearer'},
        )

    await redis_client.delete(failures_key)

    access_token = create_access_token(user.id, user.token_version)

    return {'access_token': access_token, 'token_type': 'bearer'}
