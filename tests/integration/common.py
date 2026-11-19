from dataclasses import dataclass
from uuid import UUID

from httpx import AsyncClient

from didactica.auth.schemas import SigninResponse, SignupResponse
from didactica.models import UserRole

URL_SIGNUP_TUTOR = "/api/signup/tutor"
URL_SIGNUP_STUDENT = "/api/signup/student"

URL_SIGNIN_TUTOR = "/api/signin/tutor"
URL_SIGNIN_STUDENT = "/api/signin/student"

URL_CHECK_TOKEN = "/api/me"

URL_REFRESH_TOKEN = "/api/refresh"


URL_SEND_MESSAGE = "/api/messages"
URL_GET_MESSAGES = "/api/messages/"

DICT_URL_SIGNUP = {
    UserRole.STUDENT: URL_SIGNUP_STUDENT,
    UserRole.TUTOR: URL_SIGNUP_TUTOR,
}

DICT_URL_SIGNIN = {
    UserRole.STUDENT: URL_SIGNIN_STUDENT,
    UserRole.TUTOR: URL_SIGNIN_TUTOR,
}


def get_url_signup(role: UserRole) -> str:
    return DICT_URL_SIGNUP[role]


def get_url_signin(role: UserRole) -> str:
    return DICT_URL_SIGNIN[role]


@dataclass
class RegisterResponse:
    id: UUID
    login: str
    access_token: str
    refresh_token: str


async def register_user(
    async_client: AsyncClient,
    *,
    role: UserRole = UserRole.STUDENT,
    login: str = "user123",
    password: str = "password123",
):
    url_signup: str = get_url_signup(role)
    url_signin: str = get_url_signin(role)
    signup_resp = await async_client.post(
        url_signup, json={"login": login, "password": password}
    )
    assert signup_resp.status_code == 201
    signup_resp_model = SignupResponse.model_validate(signup_resp.json())

    signin_resp = await async_client.post(
        url_signin, json={"login": login, "password": password}
    )
    assert signin_resp.status_code == 200
    signin_resp_model = SigninResponse.model_validate(signin_resp.json())
    return RegisterResponse(
        id=signup_resp_model.id,
        login=signup_resp_model.login,
        access_token=signin_resp_model.access_token,
        refresh_token=signin_resp_model.refresh_token,
    )
