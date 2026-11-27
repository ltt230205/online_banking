from typing import Literal

from cryptography.fernet import Fernet
from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=("../../.env", ".env"), env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Online Banking API"
    app_env: str = "development"
    jwt_secret_key: SecretStr = SecretStr("change-this-jwt-secret-in-real-environments")
    jwt_algorithm: str = "HS256"
    data_encryption_key: SecretStr
    data_hash_key: SecretStr = Field(min_length=32)
    otp_hash_key: SecretStr = Field(min_length=32)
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
    password_reset_ttl_minutes: int = Field(default=15, ge=5, le=60)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    redis_url: str = "redis://127.0.0.1:6379/0"
    # Comma-separated browser origins allowed by CORS. "*" is rejected when APP_ENV=production.
    cors_origins: str = "http://127.0.0.1:8000,http://localhost:8000"
    rate_limit_enabled: bool = True
    # Empty means "use REDIS_URL"; tests use memory://.
    rate_limit_storage_uri: str = ""
    cache_enabled: bool = True
    cache_prefix: str = "ob"
    # Background jobs (RQ on REDIS_URL). Without a live worker e-mail is sent inline.
    queue_enabled: bool = True
    queue_name: str = "default"
    job_result_ttl_seconds: int = Field(default=3600, ge=60, le=86400)

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @model_validator(mode="after")
    def _no_wildcard_cors_in_production(self) -> "Settings":
        try:
            Fernet(self.data_encryption_key.get_secret_value().encode())
        except (ValueError, TypeError) as exc:
            raise ValueError("DATA_ENCRYPTION_KEY must be a valid Fernet key") from exc
        keys = [self.data_encryption_key.get_secret_value(), self.data_hash_key.get_secret_value(),
                self.otp_hash_key.get_secret_value(), self.jwt_secret_key.get_secret_value()]
        if len(set(keys)) != len(keys):
            raise ValueError("Encryption, blind index, OTP and JWT keys must be different")
        if self.app_env.lower() == "production" and "*" in self.cors_origin_list:
            raise ValueError("CORS_ORIGINS must list explicit origins when APP_ENV=production")
        return self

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
