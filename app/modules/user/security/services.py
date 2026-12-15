lazy from datetime import datetime, timedelta, timezone
lazy from uuid import UUID

lazy import jwt
lazy from sqlalchemy import select, Update
lazy from sqlalchemy.exc import IntegrityError
lazy from sqlalchemy.ext.asyncio import AsyncSession

lazy from app.core.settings import get_settings
lazy from app.core.auth import get_password_hash, verify_password
lazy from app.modules.api_key.model import ApiKey

lazy from app.modules.user.model import User

settings = get_settings()
EMAIL_CONFIRMATION_EXPIRE_MINUTES = 30


async def request_email_change_service(
    session: AsyncSession, user_id: UUID, new_email: str, user_password: str
) -> str | None:
    user = await session.get(User, user_id)

    if user is None or not verify_password(
        user_password, user.hashed_password
    ):
        raise ValueError('Invalid or expired link')

    new_email = new_email.lower().strip()

    email_already_used = await session.scalar(
        select(User).where(User.email == new_email)
    )
    if email_already_used:
        return None

    current_time = datetime.now(tz=timezone.utc)
    token_payload = {
        'sub': str(user_id),
        'new_email': new_email,
        'purpose': 'confirm_email',
        'exp': current_time
        + timedelta(minutes=EMAIL_CONFIRMATION_EXPIRE_MINUTES),
    }

    return jwt.encode(token_payload, settings.SECRET_KEY, algorithm='HS256')


async def confirm_email_change_service(
    session: AsyncSession, token: str
) -> User:
    try:
        token_payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=['HS256']
        )
        user_id = UUID(token_payload['sub'])
        new_email = token_payload['new_email']

    except jwt.InvalidTokenError, KeyError, ValueError:
        raise ValueError('Invalid or expired link') from None

    if token_payload['purpose'] != 'confirm_email':
        raise ValueError('Invalid or expired link')

    user = await session.get(User, user_id)
    email_already_used = await session.scalar(
        select(User).where(User.email == new_email)
    )

    if not user or email_already_used:
        raise ValueError('Invalid or expired link')

    user.email = new_email

    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise ValueError('Invalid or expired link') from None

    await session.refresh(user)
    return user


async def change_password_service(
    session: AsyncSession,
    user_id: UUID,
    current_password: str,
    new_password: str,
    confirm_password: str,
):
    if new_password != confirm_password:
        raise ValueError('password does not match')

    if current_password == new_password:
        raise ValueError('New password cannot be the same')

    user = await session.get(User, user_id)
    if not user:
        raise ValueError('User not found')

    if not verify_password(current_password, user.hashed_password):
        raise ValueError('Current password does not match')

    user.hashed_password = get_password_hash(new_password)
    user.token_version += 1

    stmt = (
        Update(ApiKey)
        .where(ApiKey.user_id == user_id, ApiKey.revoked_at.is_(None))
        .values(revoked_at=datetime.now(tz=timezone.utc))
    )

    await session.execute(stmt)
    await session.commit()
    await session.refresh(user)
