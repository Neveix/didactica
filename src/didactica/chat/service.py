import logging
from datetime import UTC, datetime
from uuid import UUID

from fastapi import UploadFile, WebSocket

from didactica.auth.deps import DbSession
from didactica.chat.schemas import Message
from didactica.chat.storage import S3Wrapper, ensure_files_sizes, upload_files
from didactica.models import MessageDB, UserDB

logger = logging.getLogger(__name__)


class ConnectionManager:
    def __init__(self):
        self.active: dict[UUID, set[WebSocket]] = {}

    async def connect(self, user_id: UUID, ws: WebSocket) -> None:
        self.active.setdefault(user_id, set()).add(ws)

    def disconnect(self, user_id: UUID, ws: WebSocket) -> None:
        self.active.get(user_id, set()).discard(ws)

    async def send_to_user(self, user_id: UUID, data: dict) -> None:
        for ws in self.active.get(user_id, set()):
            await ws.send_json(data)


class UploadFileError(Exception):
    pass


async def create_message(
    db: DbSession,
    s3w: S3Wrapper,
    text: str,
    sender: UserDB,
    recipient: UserDB,
    files: list[UploadFile],
) -> Message:
    "Creates a message in db and uploads files in s3. On failure, cleans created elements and bypasses exceptions"
    ensure_files_sizes(files)

    msg_db = MessageDB(
        sender_id=sender.id,
        recipient_id=recipient.id,
        text=text,
        created_at=datetime.now(UTC),
    )
    db.add(msg_db)
    await db.commit()
    await db.refresh(msg_db)

    try:
        file_keys = upload_files(
            s3w,
            files,
            sender.id,
            msg_db.id,
        )

    except Exception as e:
        logger.exception("send_message caught uploading error")
        try:
            await db.delete(msg_db)
            await db.commit()
        except Exception:
            logger.exception("failed to rollback message %s", msg_db.id)
        raise UploadFileError() from e

    return Message(
        id=msg_db.id,
        text=text,
        sender_login=sender.login,
        recipient_login=recipient.login,
        created_at=msg_db.created_at,
        file_keys=file_keys,
    )
