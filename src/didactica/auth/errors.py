from enum import StrEnum

from fastapi import HTTPException


class ErrorCode(StrEnum):
    INVALID_CREDENTIALS = "ERR_INVALID_CREDENTIALS"
    INVALID_TOKEN = "ERR_INVALID_TOKEN"
    FORBIDDEN = "FORBIDDEN"


def auth_error() -> HTTPException:
    return HTTPException(
        status_code=401,
        detail={
            "code": ErrorCode.INVALID_CREDENTIALS,
            "message": "Invalid credentials",
        },
    )


def invalid_token_error() -> HTTPException:
    return HTTPException(
        status_code=401,
        detail={
            "code": ErrorCode.INVALID_TOKEN,
            "message": "Invalid token",
        },
    )


def forbidden_error() -> HTTPException:
    return HTTPException(
        status_code=403,
        detail={
            "code": ErrorCode.FORBIDDEN,
            "message": "Forbidden",
        },
    )
