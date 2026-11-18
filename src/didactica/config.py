from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class SettingsModel(BaseSettings):
    database_url: str = "postgresql+asyncpg://neveix:@localhost:5432/didactica"
    database_name: str = "didactica"
    database_admin_url: str = "postgresql://neveix:@localhost:5432/postgres"
    debug: bool = False

    model_config = SettingsConfigDict(env_prefix="didactica_", env_file=".env")
    jwt_secret_key: str = Field(
        min_length=32, default="", validate_default=True
    )
    bcrypt_rounds: int = 12


@lru_cache
def get_settings() -> SettingsModel:
    return SettingsModel()
