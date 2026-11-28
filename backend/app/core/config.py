"""Application settings loaded from environment variables / .env file."""

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field
from typing import List


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # --- App database ---
    app_db_host: str = "localhost"
    app_db_port: int = 5432
    app_db_name: str = "dbguardian_app"
    app_db_user: str = "dbguardian_user"
    app_db_password: str = "CHANGE_ME"

    # --- Lab database (read-only SQL Workbench) ---
    lab_db_host: str = "localhost"
    lab_db_port: int = 5432
    lab_db_name: str = "dbguardian_lab"
    lab_db_user: str = "dbguardian_lab_readonly"
    lab_db_password: str = "CHANGE_ME"

    # --- Security ---
    secret_key: str = "CHANGE_ME_please_set_a_real_secret"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    # --- CORS ---
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    # --- Backup ---
    backup_dir: str = "./backups"
    pg_dump_path: str = "pg_dump"
    pg_restore_path: str = "pg_restore"

    # --- Scheduler ---
    health_check_interval_seconds: int = 60

    @property
    def app_db_url(self) -> str:
        return (
            f"postgresql+psycopg://{self.app_db_user}:{self.app_db_password}"
            f"@{self.app_db_host}:{self.app_db_port}/{self.app_db_name}"
        )

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()

