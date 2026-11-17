from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from didactica.db import get_db

DbSession = Annotated[AsyncSession, Depends(get_db)]
