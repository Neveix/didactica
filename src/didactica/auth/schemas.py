from uuid import UUID

from pydantic import BaseModel, Field

from didactica.models import UserRole


class SignRequestFieldsBase(BaseModel):
    login: str
    password: str = Field(min_length=6)


class StudentSignupRequest(SignRequestFieldsBase):
    pass


class StudentSignupResponse(BaseModel):
    id: UUID
    login: str


class TutorSignupRequest(SignRequestFieldsBase):
    pass


class TutorSignupResponse(BaseModel):
    id: UUID
    login: str


class StudentSigninRequest(SignRequestFieldsBase):
    pass


class StudentSigninResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str


class TutorSigninRequest(SignRequestFieldsBase):
    pass


class TutorSigninResponse(BaseModel):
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
