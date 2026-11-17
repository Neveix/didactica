from uuid import UUID

from pydantic import BaseModel, Field

from didactica.models import UserRole


class SignupRequest(BaseModel):
    login: str
    password: str = Field(min_length=6)


class SignupResponse(BaseModel):
    id: UUID
    login: str


class SigninRequest(BaseModel):
    login: str
    password: str = Field(min_length=6)


class SigninResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str


class MeResponse(BaseModel):
    id: UUID
    login: str
    role: UserRole


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class RefreshTokenResponse(BaseModel):
    access_token: str
    refresh_token: str
