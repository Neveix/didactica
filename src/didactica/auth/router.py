from datetime import UTC, datetime, timedelta
from typing import Annotated, Protocol, cast
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from didactica.auth.errors import (
    auth_error,
    forbidden_error,
    invalid_token_error,
)
from didactica.auth.security import (
    create_access_token,
    create_refresh_token,
    decode_access_token,
    decode_refresh_token,
    hash_password,
    verify_password,
)
from didactica.db import get_db
from didactica.models import RefreshTokenDB, User, UserRole

from .schemas import (
    MeResponse,
    RefreshTokenRequest,
    RefreshTokenResponse,
    StudentSigninRequest,
    StudentSigninResponse,
    StudentSignupRequest,
    StudentSignupResponse,
    TutorSigninRequest,
    TutorSigninResponse,
    TutorSignupRequest,
    TutorSignupResponse,
)

router = APIRouter(prefix="/api")

DbSession = Annotated[AsyncSession, Depends(get_db)]

security = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(security)
    ],
    db: DbSession,
) -> User:
    if credentials is None:
        raise invalid_token_error()

    payload = decode_access_token(credentials.credentials)
    if payload is None:
        raise invalid_token_error()

    user = await db.get(User, UUID(payload.id))
    if user is None:
        raise invalid_token_error()

    return user


async def get_current_student(
    user: Annotated[User, Depends(get_current_user)],
) -> User:
    if user.role != UserRole.STUDENT:
        raise forbidden_error()
    return user


async def get_current_tutor(
    user: Annotated[User, Depends(get_current_user)],
) -> User:
    if user.role != UserRole.TUTOR:
        raise forbidden_error()
    return user


@router.post(
    "/signup/student", status_code=201, response_model=StudentSignupResponse
)
async def signup_student(
    r: StudentSignupRequest,
    db: DbSession,
) -> StudentSignupResponse:
    existing = await db.scalar(select(User).where(User.login == r.login))
    if existing is not None:
        raise HTTPException(status_code=409, detail="Login already taken")

    user = User(
        login=r.login,
        password_hash=hash_password(r.password),
        role=UserRole.STUDENT,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    return StudentSignupResponse(
        id=user.id,
        login=user.login,
    )


@router.post(
    "/signup/tutor", status_code=201, response_model=TutorSignupResponse
)
async def signup_tutor(
    r: TutorSignupRequest,
    db: DbSession,
) -> TutorSignupResponse:
    existing = await db.scalar(select(User).where(User.login == r.login))
    if existing is not None:
        raise HTTPException(status_code=409, detail="Login already taken")

    user = User(
        login=r.login,
        password_hash=hash_password(r.password),
        role=UserRole.TUTOR,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    return TutorSignupResponse(
        id=user.id,
        login=user.login,
    )


class UserScheme(Protocol):
    id: UUID
    login: str
    role: UserRole


async def issue_refresh_token(db: DbSession, user: UserScheme) -> str:
    "Needs await db.commit() after use"
    jti = uuid4()
    now = datetime.now(UTC)
    expires_at = now + timedelta(days=7)

    db.add(
        RefreshTokenDB(
            jti=jti,
            user_id=user.id,
            role=user.role,
            expires_at=expires_at,
            created_at=now,
        )
    )

    return create_refresh_token(
        id=user.id,
        login=user.login,
        jti=jti,
        role=user.role,
        exp=expires_at,
        iat=now,
    )


@router.post(
    "/signin/student", status_code=200, response_model=StudentSigninResponse
)
async def signin_student(
    r: StudentSigninRequest,
    db: DbSession,
) -> StudentSigninResponse:
    user: User | None = await db.scalar(
        select(User).where(
            (User.login == r.login) & (User.role == UserRole.STUDENT)
        )
    )
    if user is None:
        raise auth_error()

    if not verify_password(r.password, user.password_hash):
        raise auth_error()

    refresh_token = await issue_refresh_token(
        db=db,
        user=cast(UserScheme, user),
    )
    await db.commit()

    return StudentSigninResponse(
        access_token=create_access_token(
            id=user.id,
            login=user.login,
            role=user.role,
        ),
        refresh_token=refresh_token,
        token_type="bearer",
    )


@router.post(
    "/signin/tutor", status_code=200, response_model=TutorSigninResponse
)
async def signin_tutor(
    r: TutorSigninRequest,
    db: DbSession,
) -> TutorSigninResponse:
    user: User | None = await db.scalar(
        select(User).where(
            (User.login == r.login) & (User.role == UserRole.TUTOR)
        )
    )

    if user is None:
        raise auth_error()

    if not verify_password(r.password, user.password_hash):
        raise auth_error()

    refresh_token = await issue_refresh_token(
        db=db,
        user=cast(UserScheme, user),
    )
    await db.commit()

    return TutorSigninResponse(
        access_token=create_access_token(
            id=user.id,
            login=user.login,
            role=user.role,
        ),
        refresh_token=refresh_token,
        token_type="bearer",
    )


@router.get("/me", status_code=200, response_model=MeResponse)
async def check_token_student(
    db: DbSession,
    user: Annotated[User, Depends(get_current_user)],
) -> MeResponse:
    return MeResponse(
        id=user.id,
        login=user.login,
        role=user.role,
    )


@router.post("/refresh", status_code=200, response_model=RefreshTokenResponse)
async def refresh_token(
    r: RefreshTokenRequest,
    db: DbSession,
) -> RefreshTokenResponse:
    decoded = decode_refresh_token(r.refresh_token)
    if decoded is None:
        raise invalid_token_error()

    record = await db.scalar(
        select(RefreshTokenDB).where(RefreshTokenDB.jti == decoded.jti)
    )
    if record is None:
        raise invalid_token_error()

    now = datetime.now(UTC)
    if record.revoked_at is not None:
        await db.execute(
            update(RefreshTokenDB)
            .where(RefreshTokenDB.user_id == record.user_id)
            .values(revoked_at=now)
        )
        await db.commit()
        raise invalid_token_error()

    if now >= record.expires_at:
        raise invalid_token_error()

    user = await db.scalar(select(User).where(User.id == record.user_id))
    if not user:
        raise invalid_token_error()

    record.revoked_at = now

    access_token = create_access_token(
        user.id,
        user.login,
        role=user.role,
    )
    refresh_token = await issue_refresh_token(db, cast(UserScheme, user))
    await db.commit()

    return RefreshTokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
    )
