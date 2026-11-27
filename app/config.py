from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Online Banking API"
    app_env: str = "development"
    jwt_secret_key: SecretStr = SecretStr("change-this-jwt-secret-in-real-environments")
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=30, ge=1, le=1440)
    postgres_db: str
    postgres_user: str
    postgres_password: SecretStr
    postgres_host: str = "localhost"
    postgres_port: int = Field(default=5432, ge=1, le=65535)
    seed_admin_password: SecretStr = SecretStr("Admin@123")
    seed_employee_password: SecretStr = SecretStr("Employee@123")
    seed_customer_password: SecretStr = SecretStr("Customer@123")
    # Outbound messages. Defaults target the local Mailpit container; Gmail works with
    # SMTP_HOST=smtp.gmail.com, SMTP_PORT=587, SMTP_USE_TLS=true and an App Password.
    smtp_host: str = "127.0.0.1"  # not "localhost": avoids a slow IPv6 attempt on Windows
    smtp_port: int = Field(default=1025, ge=1, le=65535)
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    smtp_use_tls: bool = False
    smtp_from: str = "Online Banking <no-reply@onlinebanking.local>"
    smtp_timeout_seconds: float = Field(default=10, gt=0, le=60)
    otp_channel: Literal["email", "sms", "both"] = "email"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    @property
    def database_url(self) -> str:
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        ).render_as_string(hide_password=False)


settings = Settings()
