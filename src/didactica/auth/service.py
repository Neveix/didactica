from datetime import UTC, datetime, timedelta
from typing import Protocol, cast
from uuid import UUID, uuid4

from sqlalchemy import select

from didactica.auth.errors import (
    auth_error,
    login_taken_error,
)
from didactica.auth.router import DbSession
from didactica.auth.security import (
    hash_password,
    verify_password,
)
from didactica.models import RefreshTokenDB, User, UserRole

from .schemas import (
    SigninRequest,
    SigninResponse,
    SignupRequest,
    SignupResponse,
)


class UserScheme(Protocol):
    id: UUID
    login: str
    role: UserRole


async def signup(
    r: SignupRequest,
    db: DbSession,
    role: UserRole,
) -> UserScheme:
    existing = await db.scalar(select(User).where(User.login == r.login))
    if existing is not None:
        raise login_taken_error()

    user = User(
        login=r.login,
        password_hash=hash_password(r.password),
        role=role,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    return cast(UserScheme, user)


async def signin(
    r: SigninRequest,
    db: DbSession,
    role: UserRole,
) -> UserScheme:
    user: User | None = await db.scalar(
        select(User).where((User.login == r.login) & (User.role == role))
    )
    if user is None:
        raise auth_error()

    if not verify_password(r.password, user.password_hash):
        raise auth_error()

    return cast(UserScheme, user)
