from uuid import UUID

from pydantic import BaseModel


class StudentSignupRequest(BaseModel):
    login: str
    password: str


class StudentSignupResponse(BaseModel):
    id: UUID
    login: str
