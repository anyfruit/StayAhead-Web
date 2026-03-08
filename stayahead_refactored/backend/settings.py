from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # DB
    database_url: str = "sqlite:///./stayahead.db"  # local dev default

    # CORS
    cors_origins: str = "*"  # comma-separated or *

    # Storage
    storage_root: str = "./storage"  # e.g., ./storage/client_<id>/...

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
