from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from didactica.auth.errors import auth_error, invalid_token_error
from didactica.auth.security import (
    create_access_token,
    create_refresh_token,
    decode_access_token,
    decode_refresh_token,
    hash_password,
    verify_password,
)
from didactica.db import get_db
from didactica.models import RefreshTokenDB, Student

from .schemas import (
    RefreshTokenRequest,
    RefreshTokenResponse,
    StudentCheckTokenResponse,
    StudentSigninRequest,
    StudentSigninResponse,
    StudentSignupRequest,
    StudentSignupResponse,
)

router = APIRouter(prefix="/api")

DbSession = Annotated[AsyncSession, Depends(get_db)]

security = HTTPBearer(auto_error=False)


async def get_current_student(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(security)
    ],
    db: DbSession,
) -> Student:
    if credentials is None:
        raise invalid_token_error()

    payload = decode_access_token(credentials.credentials)
    if payload is None:
        raise invalid_token_error()

    student = await db.get(Student, UUID(payload.id))
    if student is None:
        raise invalid_token_error()

    return student


@router.post(
    "/signup/student", status_code=201, response_model=StudentSignupResponse
)
async def signup_student(
    r: StudentSignupRequest,
    db: DbSession,
) -> StudentSignupResponse:
    existing = await db.scalar(select(Student).where(Student.login == r.login))
    if existing is not None:
        raise HTTPException(status_code=409, detail="Login already taken")

    student = Student(
        login=r.login,
        password_hash=hash_password(r.password),
    )
    db.add(student)
    await db.commit()
    await db.refresh(student)

    return StudentSignupResponse(
        id=student.id,
        login=student.login,
    )


async def issue_refresh_token(db: DbSession, student: Student) -> str:
    "Needs await db.commit() after use"
    jti = uuid4()
    now = datetime.now(UTC)
    expires_at = now + timedelta(days=7)

    db.add(
        RefreshTokenDB(
            jti=jti,
            student_id=student.id,
            expires_at=expires_at,
            created_at=now,
        )
    )

    return create_refresh_token(
        id=student.id,
        login=student.login,
        jti=jti,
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
    student = await db.scalar(select(Student).where(Student.login == r.login))
    if student is None:
        raise auth_error()

    if not verify_password(r.password, student.password_hash):
        raise auth_error()

    refresh_token = await issue_refresh_token(
        db=db,
        student=student,
    )
    await db.commit()

    return StudentSigninResponse(
        access_token=create_access_token(
            id=student.id,
            login=student.login,
        ),
        refresh_token=refresh_token,
        token_type="bearer",
    )


@router.get("/me", status_code=200, response_model=StudentCheckTokenResponse)
async def check_token_student(
    db: DbSession,
    student: Annotated[Student, Depends(get_current_student)],
) -> StudentCheckTokenResponse:
    return StudentCheckTokenResponse(
        id=student.id,
        login=student.login,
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
            .where(RefreshTokenDB.student_id == record.student_id)
            .values(revoked_at=now)
        )
        await db.commit()
        raise invalid_token_error()

    if now >= record.expires_at:
        raise invalid_token_error()

    student = await db.scalar(
        select(Student).where(Student.id == record.student_id)
    )
    if not student:
        raise invalid_token_error()

    record.revoked_at = now

    access_token = create_access_token(student.id, student.login)
    refresh_token = await issue_refresh_token(db, student)
    await db.commit()

    return RefreshTokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
    )
