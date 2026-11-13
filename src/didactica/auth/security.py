from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID, uuid4

import jwt
from passlib.context import CryptContext
from pydantic import BaseModel

from didactica.auth.router import DbSession
from didactica.models import RefreshTokenDB

from ..config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return pwd_context.verify(password, password_hash)


class AccessToken(BaseModel):
    id: str
    login: str
    exp: datetime
    iat: datetime
    scope: Literal["access"] = "access"


class RefreshToken(BaseModel):
    id: str
    login: str
    exp: datetime
    iat: datetime
    scope: Literal["refresh"] = "refresh"


JWT_ALGORITHM = "HS256"


def create_access_token(
    id: UUID,
    login: str,
    *,
    exp: datetime | None = None,
) -> str:
    if exp is None:
        exp = datetime.now(UTC) + timedelta(hours=1)
    payload = AccessToken(
        id=str(id),
        login=login,
        exp=exp,
        iat=datetime.now(UTC),
    )

    return jwt.encode(
        payload.model_dump(),
        settings.jwt_secret_key,
        algorithm=JWT_ALGORITHM,
    )


def decode_access_token(token: str) -> AccessToken | None:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[JWT_ALGORITHM],
        )
        return AccessToken.model_validate(payload)

    except jwt.ExpiredSignatureError:
        return None

    except jwt.InvalidTokenError:
        return None


def create_refresh_token(
    id: UUID,
    login: str,
    jti: UUID,
    *,
    exp: datetime,
    iat: datetime,
) -> str:
    payload = RefreshToken(
        id=str(id),
        login=login,
        exp=exp,
        iat=iat,
    )

    return jwt.encode(
        payload.model_dump(),
        settings.jwt_secret_key,
        algorithm=JWT_ALGORITHM,
    )
