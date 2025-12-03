"""
Configuration settings for the Time-to-Bankruptcy Clock backend.
"""

from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # API configuration
    api_title: str = "Time-to-Bankruptcy Clock API"
    api_version: str = "1.0.0"
    api_description: str = "Merton structural credit model for default risk estimation"
    
    # Server configuration
    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = True
    
    # CORS settings
    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:3000"]
    
    # Data fetcher settings
    historical_days: int = 252  # Trading days for volatility calculation (~1 year)
    
    # Merton solver settings
    solver_max_iterations: int = 100
    solver_tolerance: float = 1e-8
    
    # Default risk-free rate (fallback if API fails)
    default_risk_free_rate: float = 0.045  # 4.5%
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


# Global settings instance
settings = Settings()

