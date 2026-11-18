from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from didactica.auth.errors import (
    auth_error,
    login_taken_error,
)
from didactica.auth.security import (
    hash_password,
    verify_password,
)
from didactica.models import User, UserRole

from .schemas import (
    SigninRequest,
    SignupRequest,
)


async def signup(
    r: SignupRequest,
    db: AsyncSession,
    role: UserRole,
    crypt_context: CryptContext,
) -> User:
    existing = await db.scalar(select(User).where(User.login == r.login))
    if existing is not None:
        raise login_taken_error()

    user = User(
        login=r.login,
        password_hash=hash_password(crypt_context, r.password),
        role=role,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    return user


async def authenticate(
    r: SigninRequest,
    db: AsyncSession,
    role: UserRole,
    crypt_context: CryptContext,
) -> User:
    user: User | None = await db.scalar(
        select(User).where(User.login == r.login, User.role == role)
    )
    if user is None:
        raise auth_error()

    if not verify_password(crypt_context, r.password, user.password_hash):
        raise auth_error()

    return user
