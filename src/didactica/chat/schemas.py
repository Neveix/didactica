from uuid import UUID

from pydantic import BaseModel


class SendMessageRequest(BaseModel):
    text: str


class SendMessageResponse(BaseModel):
    id: UUID
    text: str
