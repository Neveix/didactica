from enum import StrEnum

from fastapi import HTTPException


class ErrorCode(StrEnum):
    UNKNOWN_RECIPIENT = "ERR_UNKNOWN_RECIPIENT"


def unknown_recipient() -> HTTPException:
    return HTTPException(
        status_code=404,
        detail={
            "code": ErrorCode.UNKNOWN_RECIPIENT,
            "message": "Unknown recipient",
        },
    )
