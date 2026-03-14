"""
Application configuration settings with Pydantic validation
"""

import os
from typing import Optional
from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings with environment variable support"""
    
    # Application
    app_name: str = Field(default="HR Assistant API", env="APP_NAME")
    app_version: str = Field(default="1.0.0", env="APP_VERSION")
    debug: bool = Field(default=False, env="DEBUG")
    log_level: str = Field(default="INFO", env="LOG_LEVEL")
    
    # API Configuration
    api_host: str = Field(default="0.0.0.0", env="API_HOST")
    api_port: int = Field(default=8000, env="API_PORT")
    api_prefix: str = Field(default="/api/v1", env="API_PREFIX")
    
    # Security
    secret_key: str = Field(default="your-secret-key-change-in-production", env="SECRET_KEY")
    api_key: Optional[str] = Field(default=None, env="API_KEY")
    rate_limit_per_minute: int = Field(default=60, env="RATE_LIMIT_PER_MINUTE")
    
    # Database Configuration
    database_host: str = Field(default="localhost", env="DATABASE_HOST")
    database_port: int = Field(default=3307, env="DATABASE_PORT")
    database_name: str = Field(default="hr_assistant", env="DATABASE_NAME")
    database_user: str = Field(default="hr_user", env="DATABASE_USER")
    database_password: str = Field(default="hr_password", env="DATABASE_PASSWORD")
    database_url: Optional[str] = Field(default=None, env="DATABASE_URL")
    
    # Redis Configuration
    redis_host: str = Field(default="localhost", env="REDIS_HOST")
    redis_port: int = Field(default=6379, env="REDIS_PORT")
    redis_password: Optional[str] = Field(default=None, env="REDIS_PASSWORD")
    redis_db: int = Field(default=0, env="REDIS_DB")
    
    # Google Gemini Configuration
    gemini_api_key: str = Field(..., env="GEMINI_API_KEY")
    gemini_model: str = Field(default="gemini-pro", env="GEMINI_MODEL")
    gemini_temperature: float = Field(default=0.7, env="GEMINI_TEMPERATURE")
    gemini_max_tokens: int = Field(default=1024, env="GEMINI_MAX_TOKENS")
    
    # OpenTelemetry Configuration
    otel_service_name: str = Field(default="hr-assistant", env="OTEL_SERVICE_NAME")
    otel_service_version: str = Field(default="1.0.0", env="OTEL_SERVICE_VERSION")
    otel_endpoint: str = Field(default="http://localhost:4317", env="OTEL_ENDPOINT")
    otel_headers: Optional[str] = Field(default=None, env="OTEL_HEADERS")
    
    # VictoriaMetrics Configuration
    metrics_endpoint: str = Field(default="http://localhost:8428", env="METRICS_ENDPOINT")
    metrics_path: str = Field(default="/api/v1/write", env="METRICS_PATH")
    
    # Request Configuration
    request_timeout: int = Field(default=30, env="REQUEST_TIMEOUT")
    max_retries: int = Field(default=3, env="MAX_RETRIES")
    retry_delay: float = Field(default=1.0, env="RETRY_DELAY")
    
    # Cache Configuration
    cache_ttl: int = Field(default=3600, env="CACHE_TTL")  # 1 hour
    session_ttl: int = Field(default=1800, env="SESSION_TTL")  # 30 minutes
    
    class Config:
        env_file = ".env"
        case_sensitive = False
        
    @property
    def database_url_sync(self) -> str:
        """Generate synchronous database URL"""
        if self.database_url:
            return self.database_url
        return (
            f"mysql+pymysql://{self.database_user}:{self.database_password}@"
            f"{self.database_host}:{self.database_port}/{self.database_name}"
        )
    
    @property
    def database_url_async(self) -> str:
        """Generate asynchronous database URL"""
        if self.database_url:
            return self.database_url.replace("mysql+pymysql://", "mysql+aiomysql://")
        return (
            f"mysql+aiomysql://{self.database_user}:{self.database_password}@"
            f"{self.database_host}:{self.database_port}/{self.database_name}"
        )
    
    @property
    def redis_url(self) -> str:
        """Generate Redis URL"""
        auth = f":{self.redis_password}@" if self.redis_password else ""
        return f"redis://{auth}{self.redis_host}:{self.redis_port}/{self.redis_db}"


# Global settings instance
settings = Settings()
