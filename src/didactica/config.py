from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://neveix:@localhost:5432/didactica"
    database_test_url: str = (
        "postgresql://neveix:@localhost:5432/didactica_test"
    )
    database_admin_url: str = "postgresql://neveix:@localhost:5432/postgres"
    database_test_name: str = "didactica_test"
    debug: bool = False

    model_config = SettingsConfigDict(env_prefix="didactica_", env_file=".env")
    jwt_secret_key: str = Field(
        min_length=32, default="", validate_default=True
    )


settings = Settings()
