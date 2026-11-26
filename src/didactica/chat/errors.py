from enum import StrEnum

from fastapi import HTTPException


class ErrorCode(StrEnum):
    UNKNOWN_RECIPIENT = "ERR_UNKNOWN_RECIPIENT"
    USER_NOT_FOUND = "ERR_USER_NOT_FOUND"
    INVALID_BEFORE_ID = "ERR_INVALID_BEFORE_ID"
    UNKNOWN_MESSAGE = "UNKNOWN_MESSAGE"
    EXTRA_FIELDS = "EXTRA_FIELDS"


def unknown_recipient() -> HTTPException:
    return HTTPException(
        status_code=404,
        detail={
            "code": ErrorCode.UNKNOWN_RECIPIENT,
            "message": "Unknown recipient",
        },
    )


def user_not_found() -> HTTPException:
    return HTTPException(
        status_code=404,
        detail={
            "code": ErrorCode.USER_NOT_FOUND,
            "message": "User not found",
        },
    )


def invalid_before_id() -> HTTPException:
    return HTTPException(
        status_code=400,
        detail={
            "code": ErrorCode.INVALID_BEFORE_ID,
            "message": "Invalid before ID",
        },
    )


def unknown_message() -> HTTPException:
    return HTTPException(
        status_code=404,
        detail={
            "code": ErrorCode.UNKNOWN_MESSAGE,
            "message": "Unknown Message",
        },
    )


def extra_fields_error(extra: list[str]) -> HTTPException:
    return HTTPException(
        status_code=422,
        detail={
            "code": ErrorCode.EXTRA_FIELDS,
            "message": f"Extra fields: {', '.join(extra)}",
            "extra": extra,
        },
    )
