from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

import jwt
from passlib.context import CryptContext
from pydantic import BaseModel, ValidationError

from didactica.models import UserRole

from ..config import settings

pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto",
    bcrypt__rounds=4,  # TODO: change to 12 in prod
)


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return pwd_context.verify(password, password_hash)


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


def decode_access_token(token: str) -> AccessToken | None:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[JWT_ALGORITHM],
        )
        return AccessToken.model_validate(payload)

    except jwt.ExpiredSignatureError, jwt.InvalidTokenError, ValidationError:
        return None


def decode_refresh_token(token: str) -> RefreshToken | None:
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
