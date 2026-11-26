from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class SendMessageForm(BaseModel):
    text: str
    recipient_login: str = Field(min_length=1)

    model_config = {"extra": "forbid"}


class Message(BaseModel):
    id: UUID
    text: str
    sender_login: str
    recipient_login: str
    created_at: datetime
    file_keys: list[str] = Field(default_factory=list)


class SendMessageResponse(BaseModel):
    message: Message


class GetMessagesParams(BaseModel):
    limit: int = Field(default=20, ge=1, le=100)
    before_id: UUID | None = Field(default=None)


class GetMessagesResponse(BaseModel):
    messages: list[Message]


class DeleteMessageResponse(BaseModel):
    id: UUID
    deleted_at: datetime


class WebsocketParams(BaseModel):
    token: str | None = None


class WebsocketMessage(BaseModel):
    type: Literal["type"] = "type"
    message: Message
