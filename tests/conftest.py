import os
from collections.abc import AsyncGenerator

import asyncpg
import boto3
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient, Response
from moto import mock_aws
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from didactica.auth.deps import Settings, get_db
from didactica.config import SettingsModel, get_settings
from didactica.main import app
from didactica.models import Base

test_settings = SettingsModel(_env_file=".env.test")
app.dependency_overrides[get_settings] = lambda: test_settings


@pytest.fixture
def settings():
    return test_settings


async def _create_test_db():
    conn = await asyncpg.connect(test_settings.database_admin_url)
    try:
        await conn.execute(f'CREATE DATABASE "{test_settings.database_name}"')
    except asyncpg.exceptions.DuplicateDatabaseError:
        pass
    finally:
        await conn.close()


async def _drop_test_db():
    conn = await asyncpg.connect(test_settings.database_admin_url)
    try:
        await conn.execute(f"""
            SELECT pg_terminate_backend(pg_stat_activity.pid)
            FROM pg_stat_activity
            WHERE pg_stat_activity.datname = '{test_settings.database_name}'
              AND pid <> pg_backend_pid()
        """)
        await conn.execute(
            f'DROP DATABASE IF EXISTS "{test_settings.database_name}"'
        )
    finally:
        await conn.close()


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def test_engine() -> AsyncGenerator[AsyncEngine]:
    engine = create_async_engine(
        test_settings.database_url,
        echo=False,
    )
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def test_session_local(
    test_engine: AsyncEngine,
) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(
        test_engine, expire_on_commit=False, class_=AsyncSession
    )


@pytest_asyncio.fixture(scope="session", autouse=True, loop_scope="session")
async def setup_database(
    test_engine: AsyncEngine,
) -> AsyncGenerator[None]:
    await _create_test_db()
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await _drop_test_db()


@pytest_asyncio.fixture(autouse=True, loop_scope="session")
async def clean_tables(
    test_engine: AsyncEngine, setup_database
) -> AsyncGenerator[None]:
    table_names = ", ".join(
        f'"{table.name}"' for table in Base.metadata.sorted_tables
    )
    async with test_engine.begin() as conn:
        await conn.execute(
            text(f"TRUNCATE TABLE {table_names} RESTART IDENTITY CASCADE")
        )
    yield


@pytest.fixture(autouse=True)
def override_get_db(test_session_local: async_sessionmaker[AsyncSession]):
    async def _override():
        async with test_session_local() as session:
            yield session

    app.dependency_overrides[get_db] = _override
    yield
    app.dependency_overrides.pop(get_db, None)


@pytest_asyncio.fixture(loop_scope="session")
async def db_session(
    test_session_local: async_sessionmaker[AsyncSession],
) -> AsyncGenerator[AsyncSession]:
    async with test_session_local() as session:
        yield session


@pytest_asyncio.fixture(loop_scope="session")
async def ac() -> AsyncGenerator[AsyncClient]:
    "Async client"
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport, base_url="http://test"
    ) as client:
        yield client


def get_error_code(resp: Response) -> str:
    return resp.json()["detail"]["code"]


@pytest.fixture(autouse=True)
def aws_credentials():
    pass


#     os.environ["AWS_ACCESS_KEY_ID"] = "testing"
#     os.environ["AWS_SECRET_ACCESS_KEY"] = "testing"
#     os.environ["AWS_SECURITY_TOKEN"] = "testing"
#     os.environ["AWS_SESSION_TOKEN"] = "testing"
#     os.environ["AWS_DEFAULT_REGION"] = "us-east-1"


@pytest.fixture
def s3_mock(aws_credentials, settings: Settings):
    with mock_aws():
        s3 = boto3.client("s3", region_name="us-east-1")
        s3.create_bucket(Bucket=settings.s3_bucket_name)
        yield s3
