from functools import lru_cache
from typing import Annotated

from fastapi import Depends, File, UploadFile

from didactica.chat.service import ConnectionManager


@lru_cache
def get_connection_manager() -> ConnectionManager:
    return ConnectionManager()


ConnectionManagerDep = Annotated[
    ConnectionManager, Depends(get_connection_manager)
]


UploadFileDep = Annotated[UploadFile, File(...)]
