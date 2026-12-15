lazy import hashlib
lazy import hmac
lazy import json
lazy import secrets
lazy from datetime import datetime, timedelta, timezone
lazy from http import HTTPStatus
lazy from typing import NamedTuple
lazy from uuid import UUID

lazy from fastapi import Depends, HTTPException, Request, Security
lazy from fastapi.security import APIKeyHeader, APIKeyQuery
lazy from sqlalchemy import or_, select, update
lazy from sqlalchemy.ext.asyncio import AsyncSession

lazy from app.core.database import get_session
lazy from app.core.redis import redis_client
lazy from app.modules.api_key.model import ApiKey, Scope
lazy from app.modules.user.model import User

api_key_header = APIKeyHeader(name='X-API-Key', auto_error=False)
api_key_query = APIKeyQuery(name='key', auto_error=False)

KEY_PARTS = 3
CACHE_SECONDS = 60


class KeyInfo(NamedTuple):
    key_id: UUID
    scopes: frozenset[str]
    expires_at: datetime | None


def generate_api_key() -> tuple[str, str]:
    prefix = secrets.token_hex(4)
    raw_key = f'lk_{prefix}_{secrets.token_urlsafe(32)}'
    return raw_key, prefix


def hash_api_key(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode()).hexdigest()


def unauthorized() -> HTTPException:
    return HTTPException(
        status_code=HTTPStatus.UNAUTHORIZED,
        detail='Invalid API key',
        headers={'WWW-Authenticate': 'ApiKey'},
    )


def cache_name(key_hash: str) -> str:
    return f'api_key:{key_hash}'


async def forget_api_key(key_hash: str) -> None:
    # Called on revoke so the change applies in every app instance
    await redis_client.delete(cache_name(key_hash))


async def load_key(
    session: AsyncSession, raw_key: str, key_hash: str, now: datetime
) -> KeyInfo:
    parts = raw_key.split('_')
    prefix = parts[1] if len(parts) == KEY_PARTS else ''
    row = (
        await session.execute(
            select(ApiKey, User)
            .join(User, ApiKey.user_id == User.id)
            .where(ApiKey.prefix == prefix)
        )
    ).first()
    if row is None:
        raise unauthorized()

    api_key, user = row
    if not hmac.compare_digest(api_key.key_hash, key_hash):
        raise unauthorized()
    if api_key.revoked_at is not None or not user.is_active:
        raise unauthorized()
    if api_key.expires_at is not None and api_key.expires_at <= now:
        raise unauthorized()

    # Update last_used_at at most once every 5 minutes
    stale_before = now - timedelta(minutes=5)
    if api_key.last_used_at is None or api_key.last_used_at < stale_before:
        await session.execute(
            update(ApiKey)
            .where(
                ApiKey.id == api_key.id,
                or_(
                    ApiKey.last_used_at.is_(None),
                    ApiKey.last_used_at < stale_before,
                ),
            )
            .values(last_used_at=now)
        )
        await session.commit()

    return KeyInfo(
        key_id=api_key.id,
        scopes=frozenset(api_key.scopes),
        expires_at=api_key.expires_at,
    )


def encode(info: KeyInfo) -> str:
    return json.dumps({
        'key_id': str(info.key_id),
        'scopes': sorted(info.scopes),
        'expires_at': info.expires_at.isoformat() if info.expires_at else None,
    })


def decode(value: str) -> KeyInfo:
    data = json.loads(value)
    return KeyInfo(
        key_id=UUID(data['key_id']),
        scopes=frozenset(data['scopes']),
        expires_at=datetime.fromisoformat(data['expires_at'])
        if data['expires_at']
        else None,
    )


async def check_key(session: AsyncSession, raw_key: str) -> KeyInfo:
    key_hash = hash_api_key(raw_key)
    now = datetime.now(tz=timezone.utc)

    cached = await redis_client.get(cache_name(key_hash))
    if cached is not None:
        info = decode(cached)
    else:
        info = await load_key(session, raw_key, key_hash, now)
        await redis_client.set(
            cache_name(key_hash), encode(info), ex=CACHE_SECONDS
        )

    # A cached key can expire before its cache entry does
    if info.expires_at is not None and info.expires_at <= now:
        await forget_api_key(key_hash)
        raise unauthorized()
    return info


def require_scope(scope: Scope, allow_query: bool = False):
    async def dependency(
        request: Request,
        session: AsyncSession = Depends(get_session),
        header_key: str | None = Security(api_key_header),
        query_key: str | None = Security(api_key_query),
    ):
        raw_key = header_key or (query_key if allow_query else None)
        if not raw_key:
            raise unauthorized()

        info = await check_key(session, raw_key)
        if scope not in info.scopes:
            raise HTTPException(
                status_code=HTTPStatus.FORBIDDEN,
                detail='API key lacks the required scope',
            )

        # Used by the rate limiter to count requests per key
        request.state.client = f'key:{info.key_id}'

    return dependency
