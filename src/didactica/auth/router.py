from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from didactica.db import get_db
from didactica.models import Student

from .schemas import StudentSignupRequest, StudentSignupResponse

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

    student = Student(login=r.login, password_hash=r.password)
    db.add(student)
    await db.commit()
    await db.refresh(student)

    return StudentSignupResponse(id=student.id, login=student.login)
