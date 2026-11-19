from uuid import UUID

from pydantic import BaseModel, Field


class SendMessageRequest(BaseModel):
    text: str
    recipient_login: str = Field(min_length=1)


class SendMessageResponse(BaseModel):
    id: UUID
    text: str
    sender_login: str
    recipient_login: str
