from collections.abc import AsyncGenerator

import asyncpg
import pytest
from httpx import ASGITransport, AsyncClient, Response
from sqlalchemy import NullPool
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from didactica.config import settings
from didactica.db import get_db
from didactica.main import app
from didactica.models import Base

test_engine = create_async_engine(
    settings.database_test_url,
    poolclass=NullPool,
)

TestSessionLocal = async_sessionmaker(
    test_engine, expire_on_commit=False, class_=AsyncSession
)


async def override_get_db():
    async with TestSessionLocal() as session:
        yield session


app.dependency_overrides[get_db] = override_get_db


async def _create_test_db():
    conn = await asyncpg.connect(settings.database_admin_url)
    try:
        await conn.execute(f'CREATE DATABASE "{settings.database_test_name}"')
    except asyncpg.exceptions.DuplicateDatabaseError:
        pass
    finally:
        await conn.close()


async def _drop_test_db():
    conn = await asyncpg.connect(settings.database_admin_url)
    try:
        await conn.execute(f"""
            SELECT pg_terminate_backend(pg_stat_activity.pid)
            FROM pg_stat_activity
            WHERE pg_stat_activity.datname = '{settings.database_test_name}'
              AND pid <> pg_backend_pid()
        """)
        await conn.execute(
            f'DROP DATABASE IF EXISTS "{settings.database_test_name}"'
        )
    finally:
        await conn.close()


async def _setup_tables():
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def _drop_tables():
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture(scope="session", autouse=True)
async def setup_database():
    await _create_test_db()
    await _setup_tables()
    yield
    await _drop_tables()
    await test_engine.dispose()
    await _drop_test_db()


@pytest.fixture
async def db_session():
    async with TestSessionLocal() as session:
        yield session


@pytest.fixture
async def async_client():
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport, base_url="http://test"
    ) as client:
        yield client


@pytest.fixture(autouse=True)
async def clean_tables():
    yield
    async with test_engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            await conn.execute(table.delete())


def get_error_code(resp: Response) -> str:
    return resp.json()["detail"]["code"]
