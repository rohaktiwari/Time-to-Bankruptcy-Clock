"""
Pydantic schemas for API request/response models.

These define the data structures for the Time-to-Bankruptcy Clock API.
"""

from pydantic import BaseModel, Field
from typing import List, Optional


# ==============================================================================
# Data Fetcher Schemas
# ==============================================================================

class EquityData(BaseModel):
    """Market data for equity valuation."""
    ticker: str = Field(..., description="Stock ticker symbol")
    current_price: float = Field(..., gt=0, description="Current stock price")
    shares_outstanding: int = Field(..., gt=0, description="Number of shares outstanding")
    historical_prices: List[float] = Field(..., min_length=20, description="Daily closing prices")
    
    @property
    def market_cap(self) -> float:
        """Compute market capitalization (equity value)."""
        return self.current_price * self.shares_outstanding


class DebtData(BaseModel):
    """Debt structure data for a company."""
    total_debt: float = Field(..., ge=0, description="Total debt outstanding")
    short_term_debt: float = Field(default=0.0, ge=0, description="Debt due within 1 year")
    long_term_debt: float = Field(default=0.0, ge=0, description="Long-term debt")


# ==============================================================================
# Merton Model Schemas
# ==============================================================================

class MertonInputs(BaseModel):
    """Input parameters for the Merton model."""
    equity_value: float = Field(..., gt=0, description="Observed equity value (market cap)")
    equity_volatility: float = Field(..., gt=0, lt=5, description="Annualized equity volatility")
    debt_face_value: float = Field(..., gt=0, description="Face value of debt (default barrier)")
    risk_free_rate: float = Field(..., ge=0, lt=1, description="Risk-free interest rate")
    horizon_years: float = Field(default=1.0, gt=0, le=30, description="Time horizon in years")


class MertonSolution(BaseModel):
    """Solution from the Merton model solver."""
    asset_value: float = Field(..., gt=0, description="Implied firm asset value V")
    asset_volatility: float = Field(..., gt=0, description="Implied asset volatility σ_A")
    d1: float = Field(..., description="Black-Scholes d1 parameter")
    d2: float = Field(..., description="Black-Scholes d2 parameter")
    iterations: int = Field(..., ge=0, description="Number of solver iterations")
    converged: bool = Field(..., description="Whether solver converged")


class DefaultRiskMetrics(BaseModel):
    """Default risk metrics computed from the Merton model."""
    distance_to_default: float = Field(..., description="Distance to default in σ units")
    default_probability: float = Field(..., ge=0, le=1, description="Probability of default")


# ==============================================================================
# Stress Scenario Schemas
# ==============================================================================

class StressScenario(BaseModel):
    """A stress test scenario with modified parameters."""
    name: str = Field(..., description="Scenario name (e.g., 'higher_volatility')")
    description: str = Field(..., description="Human-readable description")
    equity_volatility: Optional[float] = Field(None, description="Modified equity volatility")
    debt_face_value: Optional[float] = Field(None, description="Modified debt level")
    risk_free_rate: Optional[float] = Field(None, description="Modified risk-free rate")
    distance_to_default: float = Field(..., description="DD under this scenario")
    default_probability: float = Field(..., ge=0, le=1, description="PD under this scenario")


# ==============================================================================
# API Response Schemas
# ==============================================================================

class TTBInputs(BaseModel):
    """Input values used in the computation (for transparency)."""
    equity_value: float = Field(..., description="Observed equity value (market cap)")
    equity_volatility: float = Field(..., description="Historical equity volatility")
    debt_face_value: float = Field(..., description="Total debt used as default barrier")
    risk_free_rate: float = Field(..., description="Risk-free rate used")
    asset_value: float = Field(..., description="Solved asset value V")
    asset_volatility: float = Field(..., description="Solved asset volatility σ_A")


class TTBResponse(BaseModel):
    """Response from the /api/ttb endpoint."""
    ticker: str = Field(..., description="Stock ticker symbol")
    horizon_years: float = Field(..., description="Time horizon in years")
    distance_to_default: float = Field(..., description="Distance to default (σ units)")
    default_probability: float = Field(..., description="Probability of default over horizon")
    risk_level: str = Field(..., description="Risk classification (Low/Medium/High/Critical)")
    inputs: TTBInputs = Field(..., description="Input parameters used")
    stress_scenarios: List[StressScenario] = Field(..., description="Stress test results")


class HealthResponse(BaseModel):
    """Health check response."""
    status: str = Field(default="healthy")
    version: str = Field(default="1.0.0")


class ErrorResponse(BaseModel):
    """Error response schema."""
    error: str = Field(..., description="Error type")
    detail: str = Field(..., description="Detailed error message")
    ticker: Optional[str] = Field(None, description="Ticker if applicable")

