from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.settings import get_settings
from app.core.auth import get_password_hash
from app.modules.user.model import User, UserRole
from app.api.v1.modules.user.schemas import (
    AdminUserUpdate,
    UserCreate,
    UserUpdate,
)

settings = get_settings()
EMAIL_CONFIRMATION_EXPIRE_MINUTES = 30


async def get_users_service(
    session: AsyncSession, offset: int = 0, limit: int = 50
) -> list[User]:
    users = await session.scalars(
        select(User).order_by(User.created_at).offset(offset).limit(limit)
    )
    return list(users.all())


async def create_user_service(
    session: AsyncSession, user_data: UserCreate
) -> User:
    email = user_data.email.lower()

    duplicate_user = await session.scalar(
        select(User).where(
            (User.username == user_data.username) | (User.email == email)
        )
    )

    if duplicate_user:
        raise ValueError('Username or email already exists.')

    new_user = User(
        username=user_data.username,
        email=email,
        hashed_password=get_password_hash(user_data.password),
        role=user_data.role,
    )

    session.add(new_user)

    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise ValueError('Username or email already exists.') from None

    await session.refresh(new_user)
    return new_user


async def update_user_service(
    session: AsyncSession,
    user_id: UUID,
    user_data: UserUpdate | AdminUserUpdate,
) -> User | None:
    target_user = await session.get(User, user_id)
    if not target_user:
        return None

    updated_fields = user_data.model_dump(exclude_unset=True)

    if 'password' in updated_fields:
        updated_fields['hashed_password'] = get_password_hash(
            updated_fields.pop('password')
        )

    conflicting_user = await session.scalar(
        select(User).where(
            (User.id != user_id)
            & or_(
                User.username == updated_fields.get('username'),
                User.email == updated_fields.get('email'),
            ),
        )
    )
    if conflicting_user:
        raise ValueError('Username or email already exists.')

    is_losing_admin_access = (
        target_user.role == UserRole.ADMIN
        and target_user.is_active
        and (
            updated_fields.get('role', UserRole.ADMIN) != UserRole.ADMIN
            or updated_fields.get('is_active', True) is False
        )
    )
    if is_losing_admin_access:
        active_admins_count = await session.scalar(
            select(func.count())
            .select_from(User)
            .where(User.role == UserRole.ADMIN, User.is_active.is_(True))
        )
        if active_admins_count <= 1:
            raise ValueError('Cannot remove the last active admin.')

    for field, value in updated_fields.items():
        setattr(target_user, field, value)

    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise ValueError('Username or email already exists.') from None

    await session.refresh(target_user)
    return target_user


async def request_email_change_service(
    session: AsyncSession, user_id: UUID, new_email: str
) -> str | None:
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
        + timedelta(minutes=EMAIL_CONFIRMATION_EXPIRE_MINUTES)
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