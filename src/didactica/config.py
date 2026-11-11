from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://neveix:@localhost:5432/didactica"
    database_test_url: str = (
        "postgresql+asyncpg://neveix:@localhost:5432/didactica_test"
    )
    database_admin_url: str = "postgresql://neveix:@localhost:5432/postgres"
    database_test_name: str = "didactica_test"
    debug: bool = False

    model_config = {"env_prefix": "DIDACTICA_"}


settings = Settings()
