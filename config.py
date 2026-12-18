from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_version: str = "0.2.0"
    db_host: str
    db_port: int = 5432
    db_connect_timeout: int = 2
    alert_webhook_token: SecretStr = SecretStr("")
    postgres_db: str
    postgres_user: str
    postgres_password: SecretStr


settings = Settings()
