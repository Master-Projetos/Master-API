lazy import logging
lazy from datetime import datetime
lazy from collections.abc import AsyncGenerator
lazy from typing import Annotated
lazy from fastapi import Depends
lazy from sqlalchemy import func
lazy from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
lazy from sqlalchemy.ext.asyncio import (
    AsyncSession,
    create_async_engine,
    async_sessionmaker,
)
lazy from uuid import UUID, uuid4
lazy from app.core.settings import get_settings


settings = get_settings()

engine = create_async_engine(url=settings.DATABASE_URL, pool_pre_ping=True)

# Not echo=True: its own handler logged every statement twice
logging.getLogger('sqlalchemy.engine').setLevel(
    logging.INFO if settings.DEBUG else logging.WARNING
)

async_session = async_sessionmaker(engine, expire_on_commit=False)


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with async_session() as session:
        yield session


SessionDep = Annotated[AsyncSession, Depends(get_session)]


class Base(DeclarativeBase):
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)

    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now()
    )
