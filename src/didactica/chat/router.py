from uuid import uuid4

from fastapi import APIRouter

from didactica.auth.deps import DbSession
from didactica.chat.schemas import SendMessageRequest, SendMessageResponse

router = APIRouter(prefix="/api")


@router.post("/messages", status_code=201, response_model=SendMessageResponse)
async def signup_student(
    r: SendMessageRequest,
    db: DbSession,
) -> SendMessageResponse:
    return SendMessageResponse(
        id=uuid4(),
        text=r.text,
    )
