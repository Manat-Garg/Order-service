import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # Database URL - use environment variable or default to localhost for development
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "postgresql+asyncpg://postgres:postgres@localhost:5432/orders_db"
    )
    # Redis URL - use environment variable or default to localhost for development
    REDIS_URL: str = os.getenv(
        "REDIS_URL",
        "redis://localhost:6379/0"
    )
    TEAM1_USER_API: str = "http://localhost:8000"  # Team 1 user service base URL
    CACHE_TTL: int = 30  # seconds for GET caching
    SERVICE_NAME: str = os.getenv("SERVICE_NAME", "order-service")
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "local")
    TRACE_HEADER_NAME: str = os.getenv("TRACE_HEADER_NAME", "X-Request-ID")
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    SLOW_REQUEST_THRESHOLD_MS: int = int(os.getenv("SLOW_REQUEST_THRESHOLD_MS", "500"))

    class Config:
        env_file = ".env"


settings = Settings()
