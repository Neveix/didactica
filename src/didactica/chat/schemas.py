from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class SendMessageRequest(BaseModel):
    text: str
    recipient_login: str = Field(min_length=1)

    model_config = {"extra": "forbid"}


class SendMessageResponse(BaseModel):
    id: UUID
    text: str
    sender_login: str
    recipient_login: str
    created_at: datetime
