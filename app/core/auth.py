lazy import asyncio
lazy from datetime import datetime, timedelta, timezone
lazy from http import HTTPStatus
lazy from typing import Annotated
lazy from uuid import UUID

lazy import jwt
lazy from fastapi import Depends, HTTPException
lazy from fastapi.concurrency import run_in_threadpool

lazy from fastapi.security import OAuth2PasswordBearer
lazy from pwdlib import PasswordHash

lazy from sqlalchemy import select
lazy from sqlalchemy.ext.asyncio import AsyncSession

lazy from app.core.database import get_session
lazy from app.core.settings import get_settings
lazy from app.modules.user.model import User, UserRole

settings = get_settings()

password_hasher = PasswordHash.recommended()
DUMMY_PASSWORD_HASH = password_hasher.hash('dummy_password')
MAX_CONCURRENT_HASHES = 4
password_hash_semaphore = asyncio.Semaphore(MAX_CONCURRENT_HASHES)


oauth2_scheme = OAuth2PasswordBearer('api/v1/auth/token')


def get_password_hash(plain_password: str) -> str:
    return password_hasher.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return password_hasher.verify(plain_password, hashed_password)


async def authenticate_user_service(
    session: AsyncSession, email: str, password: str
):
    user = await session.scalar(
        select(User).where(User.email == email.lower().strip())
    )

    hash_to_check = user.hashed_password if user else DUMMY_PASSWORD_HASH

    async with password_hash_semaphore:
        is_password_valid = await run_in_threadpool(
            verify_password, password, hash_to_check
        )

    if not user or not is_password_valid:
        return None

    return user


def create_access_token(user_id: UUID, token_version: int) -> str:
    current_time = datetime.now(tz=timezone.utc)
    token_payload = {
        'sub': str(user_id),
        'token_version': token_version,
        'iat': current_time,
        'exp': current_time
        + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    }
    return jwt.encode(token_payload, settings.SECRET_KEY, algorithm='HS256')


async def get_current_user(
    session: AsyncSession = Depends(get_session),
    acess_token: str = Depends(oauth2_scheme),
) -> User:
    credentials_exception = HTTPException(
        status_code=HTTPStatus.UNAUTHORIZED,
        detail='Could not validate credentials',
        headers={'WWW-Authenticate': 'Bearer'},
    )
    try:
        token_payload = jwt.decode(
            acess_token, settings.SECRET_KEY, algorithms=['HS256']
        )
        user_id = UUID(token_payload['sub'])
    except jwt.InvalidTokenError, KeyError, ValueError:
        raise credentials_exception from None

    user = await session.scalar(select(User).where(User.id == user_id))
    if (
        not user
        or not user.is_active
        or token_payload.get('token_version') != user.token_version
    ):
        raise credentials_exception

    return user


async def get_current_admin(
    current_user: User = Depends(get_current_user),
) -> User:
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=HTTPStatus.FORBIDDEN,
            detail="You don't have permission to access this resource.",
        )

    return current_user


CurrentUser = Annotated[User, Depends(get_current_user)]
CurrentAdmin = Annotated[User, Depends(get_current_admin)]
