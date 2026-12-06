import logging
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import (
    APIRouter,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from sqlalchemy import and_, or_, select, tuple_, update
from sqlalchemy.orm import aliased

from didactica.auth.deps import (
    DbSession,
    SettingsDep,
    UserDep,
    check_credentials,
)
from didactica.chat.deps import ConnectionManagerDep, UploadFileDep
from didactica.chat.errors import (
    extra_fields_error,
    file_too_large_error,
    invalid_before_id,
    invalid_file_size,
    unknown_message,
    unknown_recipient,
    user_not_found,
)
from didactica.chat.schemas import (
    DeleteMessageResponse,
    GetMessagesParams,
    GetMessagesResponse,
    Message,
    SendMessageForm,
    SendMessageResponse,
    WebsocketMessage,
    WebsocketParams,
)
from didactica.chat.storage import get_s3_client
from didactica.models import MessageDB, UserDB

router = APIRouter(prefix="/api")

logger = logging.getLogger(__name__)

DEFAULT_EMPTY_FILE_LIST = File(default=[])

MAX_FILE_BYTES = 1024 * 1024 * 25


@router.post("/messages", status_code=201, response_model=SendMessageResponse)
async def send_message(
    request: Request,
    db: DbSession,
    user: UserDep,
    cm: ConnectionManagerDep,
    settings: SettingsDep,
    text: Annotated[str, Form(min_length=1)],
    recipient_login: Annotated[str, Form(min_length=1)],
    files: list[UploadFile] = DEFAULT_EMPTY_FILE_LIST,
) -> SendMessageResponse:
    form = await request.form()
    allowed = set(list(SendMessageForm.model_fields.keys()) + ["files"])
    extra = [k for k in form if k not in allowed]
    if extra:
        raise extra_fields_error(extra)

    recipient = await db.scalar(
        select(UserDB).where(UserDB.login == recipient_login)
    )
    if recipient is None:
        raise unknown_recipient()

    for file in files:
        header_len = file.headers.get("content-length")
        print(file.headers)
        try:
            if header_len is not None and int(header_len) > MAX_FILE_BYTES:
                raise file_too_large_error()
        except ValueError:
            raise invalid_file_size()

        size = file.file.seek(0, 2)
        if size > MAX_FILE_BYTES:
            raise file_too_large_error()
        file.file.seek(0)

    now = datetime.now(UTC)
    msg = MessageDB(
        sender_id=user.id,
        recipient_id=recipient.id,
        text=text,
        created_at=now,
    )
    db.add(msg)
    await db.commit()
    await db.refresh(msg)

    file_keys: list[str] = []
    for file in files:
        key = f"uploads/{user.id}/{msg.id}/{uuid4()}_{file.filename}"
        s3 = get_s3_client()
        s3.upload_fileobj(file.file, settings.s3_bucket_name, key)
        file_keys.append(key)

    msg = Message(
        id=msg.id,
        text=text,
        sender_login=user.login,
        recipient_login=recipient.login,
        created_at=msg.created_at,
        file_keys=file_keys,
    )

    try:
        await cm.send_to_user(
            recipient.id,
            WebsocketMessage(message=msg).model_dump(mode="json"),
        )

    except Exception:
        logger.exception("Failed to send WS message to user %s", recipient.id)

    return SendMessageResponse(message=msg)


@router.get(
    "/messages/{login}", status_code=200, response_model=GetMessagesResponse
)
async def get_messages(
    login: str,
    params: Annotated[GetMessagesParams, Query()],
    db: DbSession,
    user: UserDep,
) -> GetMessagesResponse:
    recipient = await db.scalar(select(UserDB).where(UserDB.login == login))
    if recipient is None:
        raise user_not_found()

    sender = aliased(UserDB)
    receiver = aliased(UserDB)

    stmt = (
        select(
            MessageDB.id,
            MessageDB.text,
            MessageDB.created_at,
            sender.login.label("sender_login"),
            receiver.login.label("recipient_login"),
        )
        .join(sender, MessageDB.sender_id == sender.id, isouter=True)
        .join(receiver, MessageDB.recipient_id == receiver.id, isouter=True)
        .where(
            or_(
                and_(
                    MessageDB.sender_id == user.id,
                    MessageDB.recipient_id == recipient.id,
                ),
                and_(
                    MessageDB.sender_id == recipient.id,
                    MessageDB.recipient_id == user.id,
                ),
            ),
            MessageDB.deleted_at.is_(None),
        )
    )

    if params.before_id is not None:
        before_msg = await db.scalar(
            select(MessageDB).where(MessageDB.id == params.before_id)
        )
        if before_msg is None:
            raise invalid_before_id()
        stmt = stmt.where(
            tuple_(MessageDB.created_at, MessageDB.id)
            < tuple_(before_msg.created_at, before_msg.id)
        )

    stmt = stmt.order_by(
        MessageDB.created_at.desc(), MessageDB.id.desc()
    ).limit(params.limit)

    rows = (await db.execute(stmt)).all()
    return GetMessagesResponse(
        messages=[
            Message(
                id=msg[0],
                text=msg[1],
                created_at=msg[2],
                sender_login=msg[3],
                recipient_login=msg[4],
            )
            for msg in rows
        ]
    )


@router.delete(
    "/messages/{message_id}",
    status_code=200,
    response_model=DeleteMessageResponse,
)
async def delete_message(
    message_id: UUID,
    db: DbSession,
    user: UserDep,
) -> DeleteMessageResponse:
    now = datetime.now(UTC)
    stmt = (
        update(MessageDB)
        .where(
            MessageDB.id == message_id,
            MessageDB.sender_id == user.id,
            MessageDB.deleted_at.is_(None),
        )
        .values(deleted_at=now)
    )
    result = await db.execute(stmt)
    if not result.merge().rowcount:
        raise unknown_message()

    await db.commit()

    return DeleteMessageResponse(
        id=message_id,
        deleted_at=now,
    )


@router.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    params: Annotated[WebsocketParams, Query()],
    db: DbSession,
    settings: SettingsDep,
    cm: ConnectionManagerDep,
):
    try:
        user = await check_credentials(db, settings, params.token)

    except HTTPException:
        await websocket.close(code=1008)
        return

    await websocket.accept()
    await cm.connect(user.id, websocket)

    try:
        while True:
            _ = await websocket.receive_text()

    except WebSocketDisconnect:
        pass

    finally:
        cm.disconnect(user.id, websocket)


@router.post("/upload", status_code=201)
async def upload_file(
    file: UploadFileDep,
    user: UserDep,
    settings: SettingsDep,
):
    key = f"uploads/{user.id}/{uuid4()}_{file.filename}"
    s3 = get_s3_client()
    s3.upload_fileobj(file.file, settings.s3_bucket_name, key)
    return {"key": key}


# ---
