from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from didactica.auth.deps import DbSession, Settings
from didactica.auth.errors import (
    forbidden_error,
    invalid_token_error,
)
from didactica.auth.security import (
    PwdContext,
    create_access_token,
    create_refresh_token,
    decode_access_token,
    decode_refresh_token,
)
from didactica.auth.service import (
    authenticate,
    signup,
)
from didactica.models import RefreshTokenDB, User, UserRole

from .schemas import (
    MeResponse,
    RefreshTokenRequest,
    RefreshTokenResponse,
    SigninRequest,
    SigninResponse,
    SignupRequest,
    SignupResponse,
)

router = APIRouter(prefix="/api")

security = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(security)
    ],
    db: DbSession,
    settings: Settings,
) -> User:
    if credentials is None:
        raise invalid_token_error()

    payload = decode_access_token(settings, credentials.credentials)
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


async def issue_refresh_token(
    db: AsyncSession,
    user: User,
    settings: Settings,
) -> str:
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
        settings=settings,
        id=user.id,
        login=user.login,
        jti=jti,
        role=user.role,
        exp=expires_at,
        iat=now,
    )


@router.post("/signup/student", status_code=201, response_model=SignupResponse)
async def signup_student(
    r: SignupRequest,
    db: DbSession,
    crypt_context: PwdContext,
) -> SignupResponse:
    user = await signup(
        r,
        db,
        UserRole.STUDENT,
        crypt_context=crypt_context,
    )
    return SignupResponse(
        id=user.id,
        login=user.login,
    )


@router.post("/signup/tutor", status_code=201, response_model=SignupResponse)
async def signup_tutor(
    r: SignupRequest,
    db: DbSession,
    crypt_context: PwdContext,
) -> SignupResponse:
    user = await signup(
        r,
        db,
        UserRole.TUTOR,
        crypt_context=crypt_context,
    )
    return SignupResponse(
        id=user.id,
        login=user.login,
    )


async def create_signin_response(
    db: AsyncSession,
    user: User,
    settings: Settings,
) -> SigninResponse:
    refresh_token = await issue_refresh_token(
        db=db,
        user=user,
        settings=settings,
    )
    await db.commit()

    return SigninResponse(
        access_token=create_access_token(
            id=user.id,
            login=user.login,
            role=user.role,
            settings=settings,
        ),
        refresh_token=refresh_token,
        token_type="bearer",
    )


@router.post("/signin/student", status_code=200, response_model=SigninResponse)
async def signin_student(
    r: SigninRequest,
    db: DbSession,
    crypt_context: PwdContext,
    settings: Settings,
) -> SigninResponse:
    user = await authenticate(
        r,
        db,
        UserRole.STUDENT,
        crypt_context=crypt_context,
    )
    return await create_signin_response(
        db,
        user,
        settings,
    )


@router.post("/signin/tutor", status_code=200, response_model=SigninResponse)
async def signin_tutor(
    r: SigninRequest,
    db: DbSession,
    crypt_context: PwdContext,
    settings: Settings,
) -> SigninResponse:
    user = await authenticate(
        r,
        db,
        UserRole.TUTOR,
        crypt_context=crypt_context,
    )
    return await create_signin_response(
        db,
        user,
        settings,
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
    settings: Settings,
) -> RefreshTokenResponse:
    decoded = decode_refresh_token(settings, r.refresh_token)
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
        settings=settings,
        id=user.id,
        login=user.login,
        role=user.role,
    )
    refresh_token = await issue_refresh_token(
        db,
        user,
        settings,
    )
    await db.commit()

    return RefreshTokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
    )
