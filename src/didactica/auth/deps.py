import logging
from collections.abc import AsyncGenerator
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Annotated, Literal
from uuid import UUID

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from passlib.context import CryptContext
from pydantic import BaseModel, ValidationError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from didactica.auth.errors import forbidden_error, invalid_token_error
from didactica.config import SettingsModel, get_settings
from didactica.models import UserDB, UserRole

# ---

logger = logging.getLogger(__name__)


@lru_cache
def _make_pwd_context(rounds: int) -> CryptContext:
    return CryptContext(
        schemes=["bcrypt"],
        deprecated="auto",
        bcrypt__rounds=rounds,
    )


def get_pwd_context(settings: SettingsDep) -> CryptContext:
    return _make_pwd_context(settings.bcrypt_rounds)


PwdContext = Annotated[CryptContext, Depends(get_pwd_context)]


def hash_password(
    crypt_context: CryptContext,
    password: str,
) -> str:
    return crypt_context.hash(password)


def verify_password(
    crypt_context: CryptContext,
    password: str,
    password_hash: str,
) -> bool:
    return crypt_context.verify(password, password_hash)


class AccessToken(BaseModel):
    id: str
    login: str
    exp: datetime
    iat: datetime
    role: UserRole
    scope: Literal["access"] = "access"


class RefreshToken(BaseModel):
    id: str
    login: str
    jti: str
    exp: datetime
    iat: datetime
    role: UserRole
    scope: Literal["refresh"] = "refresh"


JWT_ALGORITHM = "HS256"


def create_access_token(
    settings: SettingsModel,
    id: UUID,
    login: str,
    role: UserRole,
    *,
    exp: datetime | None = None,
) -> str:
    if exp is None:
        exp = datetime.now(UTC) + timedelta(hours=1)
    payload = AccessToken(
        id=str(id),
        login=login,
        role=role,
        exp=exp,
        iat=datetime.now(UTC),
    )

    return jwt.encode(
        payload.model_dump(),
        settings.jwt_secret_key,
        algorithm=JWT_ALGORITHM,
    )


def decode_access_token(
    settings: SettingsModel,
    token: str,
) -> AccessToken | None:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[JWT_ALGORITHM],
        )
        return AccessToken.model_validate(payload)

    except jwt.ExpiredSignatureError, jwt.InvalidTokenError, ValidationError:
        return None


def decode_refresh_token(
    settings: SettingsModel,
    token: str,
) -> RefreshToken | None:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[JWT_ALGORITHM],
        )
        return RefreshToken.model_validate(payload)

    except jwt.ExpiredSignatureError, jwt.InvalidTokenError, ValidationError:
        return None


def create_refresh_token(
    settings: SettingsModel,
    id: UUID,
    login: str,
    jti: UUID,
    role: UserRole,
    *,
    exp: datetime,
    iat: datetime,
) -> str:
    payload = RefreshToken(
        id=str(id),
        login=login,
        jti=str(jti),
        role=role,
        exp=exp,
        iat=iat,
    )

    return jwt.encode(
        payload.model_dump(),
        settings.jwt_secret_key,
        algorithm=JWT_ALGORITHM,
    )


# ---

SettingsDep = Annotated[SettingsModel, Depends(get_settings)]


@lru_cache
def get_async_engine(
    settings: SettingsDep,
):
    # Управляет пулом соединений
    engine = create_async_engine(
        settings.database_url,
        echo=False,
        pool_pre_ping=True,
    )
    print("engine created")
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
    print("created session local")
    return SessionLocal


SessionLocalDep = Annotated[
    async_sessionmaker[AsyncSession], Depends(get_session)
]


# Зависимость FastAPI, даёт сессию на запрос
async def get_db(
    session_local: SessionLocalDep,
) -> AsyncGenerator[AsyncSession]:
    async with session_local() as session:
        print("created session")
        yield session


DbSession = Annotated[AsyncSession, Depends(get_db)]

# ---

security = HTTPBearer(auto_error=False)


async def check_credentials(
    db: DbSession,
    settings: SettingsDep,
    credentials: str | None,
) -> UserDB:
    if credentials is None:
        raise invalid_token_error()

    payload = decode_access_token(settings, credentials)
    if payload is None:
        raise invalid_token_error()

    user = await db.get(UserDB, UUID(payload.id))
    if user is None:
        raise invalid_token_error()

    return user


async def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(security)
    ],
    db: DbSession,
    settings: SettingsDep,
) -> UserDB:
    if credentials is None:
        raise invalid_token_error()

    return await check_credentials(db, settings, credentials.credentials)


UserDep = Annotated[UserDB, Depends(get_current_user)]


async def get_current_student(
    user: UserDep,
) -> UserDB:
    if user.role != UserRole.STUDENT:
        raise forbidden_error()
    return user


StudentDep = Annotated[UserDB, Depends(get_current_student)]


async def get_current_tutor(
    user: UserDep,
) -> UserDB:
    if user.role != UserRole.TUTOR:
        raise forbidden_error()
    return user


TutorDep = Annotated[UserDB, Depends(get_current_tutor)]
