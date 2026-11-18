from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from didactica.config import SettingsModel, get_settings


def get_async_engine(
    settings: Settings,
):
    # Управляет пулом соединений
    engine = create_async_engine(
        settings.database_url,
        echo=False,
        pool_pre_ping=True,
    )
    return engine


AsyncEngineDep = Annotated[AsyncEngine, Depends(get_async_engine)]


def get_session(
    engine: AsyncEngineDep,
):
    # Фабрика сессий
    SessionLocal = async_sessionmaker(
        engine,
        expire_on_commit=False,
        class_=AsyncSession,
    )
    return SessionLocal


SessionLocalDep = Annotated[
    async_sessionmaker[AsyncSession], Depends(get_session)
]


# Зависимость FastAPI, даёт сессию на запрос
async def get_db(
    session_local: SessionLocalDep,
) -> AsyncGenerator[AsyncSession]:
    async with session_local() as session:
        yield session


DbSession = Annotated[AsyncSession, Depends(get_db)]
Settings = Annotated[SettingsModel, Depends(get_settings)]
