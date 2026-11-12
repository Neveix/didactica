from pydantic import BaseModel, Field


class SignRequestFieldsBase(BaseModel):
    login: str
    password: str = Field(min_length=6)


class SignResponseFieldsBase(BaseModel):
    pass


class StudentSignupRequest(SignRequestFieldsBase):
    pass


class StudentSignupResponse(SignResponseFieldsBase):
    id: str
    login: str


class StudentSigninRequest(SignRequestFieldsBase):
    pass


class StudentSigninResponse(SignResponseFieldsBase):
    access_token: str
    token_type: str


class StudentCheckTokenResponse(SignResponseFieldsBase):
    pass
