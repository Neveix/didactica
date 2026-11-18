from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Annotated, Literal
from uuid import UUID

import jwt
from fastapi import Depends
from passlib.context import CryptContext
from pydantic import BaseModel, ValidationError

from didactica.auth.deps import Settings
from didactica.config import SettingsModel
from didactica.models import UserRole


@lru_cache
def _make_pwd_context(rounds: int) -> CryptContext:
    return CryptContext(
        schemes=["bcrypt"],
        deprecated="auto",
        bcrypt__rounds=rounds,
    )


def get_pwd_context(settings: Settings) -> CryptContext:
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
