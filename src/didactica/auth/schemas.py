from uuid import UUID

from pydantic import BaseModel, Field


class SignRequestFieldsBase(BaseModel):
    login: str
    password: str = Field(min_length=6)


class SignResponseFieldsBase(BaseModel):
    id: UUID
    login: str


class StudentSignupRequest(SignRequestFieldsBase):
    pass


class StudentSignupResponse(SignResponseFieldsBase):
    pass


class StudentSigninRequest(SignRequestFieldsBase):
    pass


class StudentSigninResponse(SignResponseFieldsBase):
    pass


class StudentCheckTokenResponse(SignResponseFieldsBase):
    pass
