import uuid

from fastapi import APIRouter

from .schemas import StudentSignupRequest, StudentSignupResponse

router = APIRouter(prefix="/api")


@router.post(
    "/signup/student", status_code=201, response_model=StudentSignupResponse
)
async def signup_student(r: StudentSignupRequest) -> StudentSignupResponse:

    return StudentSignupResponse(id=uuid.uuid4(), login=r.login)
