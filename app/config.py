"""
Configuration
=============
All settings are loaded from environment variables.
Copy `.env.example` → `.env` and fill in your values.
"""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    finnhub_api_key: str
    finnhub_base_url: str = "https://finnhub.io/api/v1"

    angel_api_key: str
    angel_client_id: str
    angel_password: str
    angel_totp_secret: str
    mongo_uri: str = "mongodb://localhost:27017"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


# Single shared instance imported by the rest of the app
settings = Settings()
