import hashlib
import hmac
import logging
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from http import HTTPStatus
from uuid import UUID

from cachetools import TTLCache
from fastapi import Depends, HTTPException, Request, Security
from fastapi.security import APIKeyHeader, APIKeyQuery
from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.modules.api_key.model import ApiKey, Scope
from app.modules.user.model import User

api_key_header = APIKeyHeader(name='X-API-Key', auto_error=False)
api_key_query = APIKeyQuery(name='key', auto_error=False)

logger = logging.getLogger(__name__)

API_KEY_PREFIX = 'lk'
API_KEY_PARTS = 3
LAST_USED_UPDATE_INTERVAL = timedelta(minutes=5)
API_KEY_CACHE_TTL_SECONDS = 60

# Validated keys indexed by key_hash, so most requests skip the database.
# Revoking removes the entry right away (revoke_api_key_service); deactivating
# the user takes up to API_KEY_CACHE_TTL_SECONDS to apply.
api_key_cache = TTLCache(maxsize=1000, ttl=API_KEY_CACHE_TTL_SECONDS)


def generate_api_key() -> tuple[str, str]:
    # Hex prefix never contains '_', so the key can be split safely
    prefix = secrets.token_hex(4)
    secret = secrets.token_urlsafe(32)
    return f'{API_KEY_PREFIX}_{prefix}_{secret}', prefix


def hash_api_key(raw_key: str) -> str:
    # SHA-256 is enough here: the key has 256 random bits, unlike a password
    return hashlib.sha256(raw_key.encode()).hexdigest()


@dataclass(frozen=True)
class ApiKeyPrincipal:
    user: User
    key_id: UUID
    scopes: frozenset[str]
    # Kept so a cached key is still rejected once it expires
    expires_at: datetime | None


async def get_api_key_principal(
    request: Request,
    session: AsyncSession = Depends(get_session),
    raw_key: str | None = Security(api_key_header),
) -> ApiKeyPrincipal:
    return await authenticate_api_key(request, session, raw_key)


async def get_api_key_principal_or_query(
    request: Request,
    session: AsyncSession = Depends(get_session),
    header_key: str | None = Security(api_key_header),
    query_key: str | None = Security(api_key_query),
) -> ApiKeyPrincipal:
    return await authenticate_api_key(
        request, session, header_key or query_key
    )


async def authenticate_api_key(
    request: Request, session: AsyncSession, raw_key: str | None
) -> ApiKeyPrincipal:
    # Same response for every failure, so callers can't tell which check failed
    invalid_key_exception = HTTPException(
        status_code=HTTPStatus.UNAUTHORIZED,
        detail='Invalid API key',
        headers={'WWW-Authenticate': 'ApiKey'},
    )
    if not raw_key:
        logger.warning('api key rejected: no X-API-Key header or key param')
        raise invalid_key_exception

    # maxsplit=2 because the secret itself may contain '_'
    parts = raw_key.split('_', 2)
    if len(parts) != API_KEY_PARTS or parts[0] != API_KEY_PREFIX:
        logger.warning(
            "api key rejected: malformed key, expected 'lk_<prefix>_<secret>'"
        )
        raise invalid_key_exception

    key_hash = hash_api_key(raw_key)
    now = datetime.now(tz=timezone.utc)

    # Cache hit: the hash matched a key already validated, no database query
    cached_principal = api_key_cache.get(key_hash)
    if cached_principal is not None:
        is_expired = (
            cached_principal.expires_at is not None
            and cached_principal.expires_at <= now
        )
        if is_expired:
            api_key_cache.pop(key_hash, None)
            logger.warning('api key rejected: prefix %s expired', parts[1])
            raise invalid_key_exception

        request.state.client = f'key:{cached_principal.key_id}'
        return cached_principal

    row = (
        await session.execute(
            select(ApiKey, User)
            .join(User, ApiKey.user_id == User.id)
            .where(ApiKey.prefix == parts[1])
        )
    ).first()
    if row is None:
        logger.warning('api key rejected: prefix %s not found', parts[1])
        raise invalid_key_exception

    api_key, user = row
    if not hmac.compare_digest(api_key.key_hash, key_hash):
        logger.warning(
            'api key rejected: wrong secret for prefix %s', parts[1]
        )
        raise invalid_key_exception

    # Checked whenever the key is loaded from the database. Revoking applies
    # immediately (the revoke removes the cache entry); expiring is also
    # checked on cache hits; deactivating the user applies once the entry
    # leaves the cache
    is_expired = api_key.expires_at is not None and api_key.expires_at <= now
    if api_key.revoked_at is not None or is_expired or not user.is_active:
        logger.warning(
            'api key rejected: prefix %s revoked=%s expired=%s user_active=%s',
            parts[1],
            api_key.revoked_at is not None,
            is_expired,
            user.is_active,
        )
        raise invalid_key_exception

    # Repeated in the WHERE so concurrent requests write only once
    stale_before = now - LAST_USED_UPDATE_INTERVAL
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

    # Used by the rate limiter key_func
    request.state.client = f'key:{api_key.id}'

    principal = ApiKeyPrincipal(
        user=user,
        key_id=api_key.id,
        scopes=frozenset(api_key.scopes),
        expires_at=api_key.expires_at,
    )
    api_key_cache[key_hash] = principal
    return principal


def require_scope(scope: Scope, allow_query: bool = False):
    get_principal = (
        get_api_key_principal_or_query
        if allow_query
        else get_api_key_principal
    )

    async def dependency(
        principal: ApiKeyPrincipal = Depends(get_principal),
    ) -> ApiKeyPrincipal:
        if scope not in principal.scopes:
            raise HTTPException(
                status_code=HTTPStatus.FORBIDDEN,
                detail='API key lacks the required scope',
            )
        return principal

    return dependency
