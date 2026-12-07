from enum import StrEnum

from fastapi import HTTPException


class ErrorCode(StrEnum):
    UNKNOWN_RECIPIENT = "ERR_UNKNOWN_RECIPIENT"
    USER_NOT_FOUND = "ERR_USER_NOT_FOUND"
    INVALID_BEFORE_ID = "ERR_INVALID_BEFORE_ID"
    UNKNOWN_MESSAGE = "UNKNOWN_MESSAGE"
    FILE_TOO_LARGE = "FILE_TOO_LARGE"
    EXTRA_FIELDS = "EXTRA_FIELDS"
    INVALID_FILE_SIZE = "INVALID_FILE_SIZE"
    UPLOAD_FILE_ERROR = "UPLOAD_FILE_ERROR"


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


def file_too_large_error() -> HTTPException:
    return HTTPException(
        status_code=422,
        detail={
            "code": ErrorCode.FILE_TOO_LARGE,
            "message": "File too large",
        },
    )


def invalid_file_size() -> HTTPException:
    return HTTPException(
        status_code=422,
        detail={
            "code": ErrorCode.INVALID_FILE_SIZE,
            "message": "Invalid file size",
        },
    )


def upload_file_error() -> HTTPException:
    return HTTPException(
        status_code=500,
        detail={
            "code": ErrorCode.UPLOAD_FILE_ERROR,
            "message": "Upload file error",
        },
    )
