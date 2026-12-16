import os
from zoneinfo import ZoneInfo

from pydantic_settings import BaseSettings, SettingsConfigDict

VALID_ENVS = ("development", "test", "production")

ENV = os.getenv("ENV", "development")
if ENV not in VALID_ENVS:
    raise RuntimeError(f"ENV must be one of {VALID_ENVS}, got '{ENV}'")


class Settings(BaseSettings):
    ENV: str = ENV
    LOG_LEVEL: str = "INFO"
    CORS_ORIGINS: str = ""
    APP_TIMEZONE: str = "Asia/Manila"
    SUPABASE_JWT_SECRET: str = ""
    DATABASE_URL: str = ""

    # Real values live in .env.<ENV>; other variables in the file are ignored
    model_config = SettingsConfigDict(env_file=f".env.{ENV}", extra="ignore")

    @property
    def timezone(self) -> ZoneInfo:
        return ZoneInfo(self.APP_TIMEZONE)

    @property
    def cors_origin_list(self) -> list[str]:
        return [
            origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()
        ]


def check_production_cors(settings: Settings) -> None:
    origins = settings.cors_origin_list
    if settings.ENV == "production" and (
        not origins or any("localhost" in o for o in origins)
    ):
        raise RuntimeError(
            "CORS_ORIGINS must be set and must not include localhost in production"
        )


settings = Settings()
check_production_cors(settings)
