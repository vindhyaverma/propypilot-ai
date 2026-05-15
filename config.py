from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Propy Pilot"
    api_auth_key: str = Field(default="change-me", alias="API_AUTH_KEY")
    gemini_api_key: str | None = Field(default=None, alias="GEMINI_API_KEY")
    groq_api_key: str | None = Field(default=None, alias="GROQ_API_KEY")
    groq_model: str = Field(default="llama-3.3-70b-versatile", alias="GROQ_MODEL")
    twilio_account_sid: str | None = Field(default=None, alias="TWILIO_ACCOUNT_SID")
    twilio_auth_token: str | None = Field(default=None, alias="TWILIO_AUTH_TOKEN")
    twilio_phone_number: str = Field(default="whatsapp:+14155238886", alias="TWILIO_PHONE_NUMBER")
    database_url: str = Field(default="sqlite:///./propy_pilot.db", alias="DATABASE_URL")
    follow_up_delay_minutes: int = Field(default=30, alias="FOLLOW_UP_DELAY_MINUTES")
    max_follow_ups: int = Field(default=2, alias="MAX_FOLLOW_UPS")
    webhook_timeout_seconds: int = Field(default=12, alias="WEBHOOK_TIMEOUT_SECONDS")

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
