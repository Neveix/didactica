from datetime import UTC, datetime

from fastapi import APIRouter
from sqlalchemy import select

from didactica.auth.deps import DbSession, UserDep
from didactica.chat.errors import unknown_recipient
from didactica.chat.schemas import SendMessageRequest, SendMessageResponse
from didactica.models import MessageDB, UserDB

router = APIRouter(prefix="/api")


@router.post("/messages", status_code=201, response_model=SendMessageResponse)
async def send_message(
    r: SendMessageRequest,
    db: DbSession,
    user: UserDep,
) -> SendMessageResponse:
    recipient = await db.scalar(
        select(UserDB).where(UserDB.login == r.recipient_login)
    )
    if recipient is None:
        raise unknown_recipient()

    now = datetime.now(UTC)
    msg = MessageDB(
        sender_id=user.id,
        recipient_id=recipient.id,
        text=r.text,
        created_at=now,
    )
    db.add(msg)
    await db.commit()
    await db.refresh(msg)

    return SendMessageResponse(
        id=msg.id,
        text=r.text,
        sender_login=user.login,
        recipient_login=recipient.login,
        created_at=msg.created_at,
    )
