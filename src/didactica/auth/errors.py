from enum import StrEnum

from fastapi import HTTPException


class ErrorCode(StrEnum):
    INVALID_CREDENTIALS = "ERR_INVALID_CREDENTIALS"


def auth_error() -> HTTPException:
    return HTTPException(
        status_code=401,
        detail={
            "code": ErrorCode.INVALID_CREDENTIALS,
            "message": "Invalid credentials",
        },
    )
