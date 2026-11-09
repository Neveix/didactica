from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = (
        "postgresql+asyncpg://neveix:@localhost:5432/didactica_test"
    )
    debug: bool = False

    model_config = {"env_prefix": "DIDACTICA_"}


settings = Settings()
