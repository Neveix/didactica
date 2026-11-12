from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from didactica.auth.errors import auth_error, invalid_token_error
from didactica.auth.security import (
    create_access_token,
    hash_password,
    verify_password,
)
from didactica.db import get_db
from didactica.models import Student

from .schemas import (
    StudentCheckTokenResponse,
    StudentSigninRequest,
    StudentSigninResponse,
    StudentSignupRequest,
    StudentSignupResponse,
)

router = APIRouter(prefix="/api")

DbSession = Annotated[AsyncSession, Depends(get_db)]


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
        id=str(student.id),
        login=student.login,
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

    return StudentSigninResponse(
        access_token=create_access_token(
            id=student.id,
            login=student.login,
        ),
        token_type="bearer",
    )


@router.get("/me", status_code=200, response_model=StudentCheckTokenResponse)
async def check_token_student(
    db: DbSession,
) -> StudentCheckTokenResponse:
    raise invalid_token_error()
