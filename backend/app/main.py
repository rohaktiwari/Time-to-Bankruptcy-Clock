"""
Time-to-Bankruptcy Clock API

FastAPI application providing default risk estimation using the Merton structural
credit model. No AI or ML — purely classical quantitative finance.

Endpoints:
- GET /api/ttb: Compute default risk for a ticker
- GET /api/health: Health check
"""

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from typing import Optional
import logging

from app.core.config import settings
from app.schemas import (
    TTBResponse,
    TTBInputs,
    StressScenario,
    HealthResponse,
    ErrorResponse
)
from app.services.data_fetcher import (
    get_data_provider,
    compute_historical_volatility
)
from app.models.merton import (
    MertonModelInputs,
    MertonSolver,
    analyze_default_risk,
    run_stress_scenarios
)


# ==============================================================================
# Application Setup
# ==============================================================================

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title=settings.api_title,
    version=settings.api_version,
    description=settings.api_description,
    docs_url="/docs",
    redoc_url="/redoc"
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==============================================================================
# Health Check Endpoint
# ==============================================================================

@app.get(
    "/api/health",
    response_model=HealthResponse,
    tags=["Health"],
    summary="Health check endpoint"
)
async def health_check() -> HealthResponse:
    """
    Simple health check endpoint.
    
    Returns:
        HealthResponse with status and version
    """
    return HealthResponse(
        status="healthy",
        version=settings.api_version
    )


# ==============================================================================
# Time-to-Bankruptcy Endpoint
# ==============================================================================

@app.get(
    "/api/ttb",
    response_model=TTBResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Invalid ticker or parameters"},
        500: {"model": ErrorResponse, "description": "Computation error"},
    },
    tags=["Default Risk"],
    summary="Compute default risk using Merton model"
)
async def compute_ttb(
    ticker: str = Query(
        ...,
        description="Stock ticker symbol (e.g., AAPL, TSLA)",
        min_length=1,
        max_length=10
    ),
    horizon_years: float = Query(
        default=1.0,
        description="Time horizon in years",
        ge=0.25,
        le=10.0
    )
) -> TTBResponse:
    """
    Compute default risk metrics for a given stock ticker.
    
    Uses the Merton structural credit model to estimate:
    - Distance to Default (DD) in standard deviations
    - Probability of Default (PD) over the specified horizon
    - Stress scenario analysis
    
    Args:
        ticker: Stock ticker symbol
        horizon_years: Time horizon for default probability calculation
        
    Returns:
        TTBResponse with risk metrics, inputs, and stress scenarios
        
    Raises:
        HTTPException: If data fetching or computation fails
    """
    ticker = ticker.upper().strip()
    logger.info(f"Computing TTB for ticker={ticker}, horizon={horizon_years}y")
    
    # Initialize data provider
    data_provider = get_data_provider(use_mock=False)
    
    try:
        # ==================================================================
        # Step 1: Fetch market data
        # ==================================================================
        logger.info(f"Fetching equity data for {ticker}")
        equity_data = data_provider.get_equity_data(ticker)
        
        logger.info(f"Fetching debt data for {ticker}")
        debt_data = data_provider.get_debt_data(ticker)
        
        logger.info(f"Fetching risk-free rate for T={horizon_years}y")
        risk_free_rate = data_provider.get_risk_free_rate(horizon_years)
        
        # ==================================================================
        # Step 2: Compute observed values
        # ==================================================================
        
        # Equity value = market cap
        equity_value = equity_data.market_cap
        
        # Historical volatility from price series
        equity_volatility = compute_historical_volatility(
            equity_data.historical_prices,
            annualize=True
        )
        
        # Debt face value (using total debt as barrier)
        debt_face_value = debt_data.total_debt
        
        logger.info(
            f"Inputs: E={equity_value:.2e}, σ_E={equity_volatility:.2%}, "
            f"D={debt_face_value:.2e}, r={risk_free_rate:.2%}"
        )
        
        # ==================================================================
        # Step 3: Run Merton model
        # ==================================================================
        
        merton_inputs = MertonModelInputs(
            equity_value=equity_value,
            equity_volatility=equity_volatility,
            debt_face_value=debt_face_value,
            risk_free_rate=risk_free_rate,
            horizon_years=horizon_years
        )
        
        solver = MertonSolver(
            max_iterations=settings.solver_max_iterations,
            tolerance=settings.solver_tolerance
        )
        
        solution, risk_metrics = analyze_default_risk(merton_inputs, solver)
        
        logger.info(
            f"Solution: V={solution.asset_value:.2e}, σ_A={solution.asset_volatility:.2%}, "
            f"DD={risk_metrics.distance_to_default:.2f}, PD={risk_metrics.default_probability:.4%}"
        )
        
        # ==================================================================
        # Step 4: Run stress scenarios
        # ==================================================================
        
        stress_results = run_stress_scenarios(merton_inputs, solution)
        
        # Convert to response schema
        stress_scenarios = [
            StressScenario(
                name=s.name,
                description=s.description,
                equity_volatility=s.stressed_value if s.modified_param == "equity_volatility" else None,
                debt_face_value=s.stressed_value if s.modified_param == "debt_face_value" else None,
                risk_free_rate=s.stressed_value if s.modified_param == "risk_free_rate" else None,
                distance_to_default=s.distance_to_default,
                default_probability=s.default_probability
            )
            for s in stress_results
        ]
        
        # ==================================================================
        # Step 5: Build response
        # ==================================================================
        
        return TTBResponse(
            ticker=ticker,
            horizon_years=horizon_years,
            distance_to_default=round(risk_metrics.distance_to_default, 4),
            default_probability=round(risk_metrics.default_probability, 8),
            risk_level=risk_metrics.risk_level,
            inputs=TTBInputs(
                equity_value=round(equity_value, 2),
                equity_volatility=round(equity_volatility, 4),
                debt_face_value=round(debt_face_value, 2),
                risk_free_rate=round(risk_free_rate, 4),
                asset_value=round(solution.asset_value, 2),
                asset_volatility=round(solution.asset_volatility, 4)
            ),
            stress_scenarios=stress_scenarios
        )
        
    except ValueError as e:
        # Data or model errors (invalid ticker, missing data, solver failure)
        logger.warning(f"ValueError for {ticker}: {str(e)}")
        raise HTTPException(
            status_code=400,
            detail={
                "error": "invalid_request",
                "detail": str(e),
                "ticker": ticker
            }
        )
    
    except Exception as e:
        # Unexpected errors
        logger.error(f"Unexpected error for {ticker}: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail={
                "error": "computation_error",
                "detail": f"An unexpected error occurred: {str(e)}",
                "ticker": ticker
            }
        )


# ==============================================================================
# Root redirect
# ==============================================================================

@app.get("/", include_in_schema=False)
async def root():
    """Redirect root to docs."""
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url="/docs")


# ==============================================================================
# Run with uvicorn (for development)
# ==============================================================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug
    )

