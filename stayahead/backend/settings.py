from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # DB
    database_url: str = "sqlite:///./stayahead.db"  # local dev default

    # Auth
    jwt_secret: str = "CHANGE_ME"  # override in Railway env
    jwt_algorithm: str = "HS256"
    jwt_exp_minutes: int = 60 * 24 * 7

    # CORS
    cors_origins: str = "*"  # comma-separated or *

    # Storage
    storage_root: str = "./user_data"

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
