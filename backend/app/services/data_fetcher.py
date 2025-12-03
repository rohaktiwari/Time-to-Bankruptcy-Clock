"""
Data fetcher service for market and financial data.

This module provides a pluggable abstraction for fetching:
- Equity data (prices, shares outstanding)
- Debt data (total debt, short/long term breakdown)
- Risk-free rates

Current implementation: yfinance
Future: Can swap in Bloomberg, Refinitiv, or other providers.
"""

import numpy as np
import yfinance as yf
from datetime import datetime, timedelta
from typing import Optional, Protocol
from abc import ABC, abstractmethod

from app.schemas import EquityData, DebtData
from app.core.config import settings


# ==============================================================================
# Abstract Data Provider Interface
# ==============================================================================

class DataProviderProtocol(Protocol):
    """Protocol defining the data provider interface."""
    
    def get_equity_data(self, ticker: str) -> EquityData:
        """Fetch equity market data for a ticker."""
        ...
    
    def get_debt_data(self, ticker: str) -> DebtData:
        """Fetch debt structure data for a ticker."""
        ...
    
    def get_risk_free_rate(self, maturity_years: float) -> float:
        """Get risk-free rate for a given maturity."""
        ...


# ==============================================================================
# yfinance Implementation
# ==============================================================================

class YFinanceDataProvider:
    """
    Data provider using yfinance for market data.
    
    Note: yfinance is a free, unofficial Yahoo Finance API wrapper.
    Data quality and availability may vary.
    """
    
    def __init__(self, historical_days: int = 252):
        """
        Initialize the provider.
        
        Args:
            historical_days: Number of trading days for historical data (~252 = 1 year)
        """
        self.historical_days = historical_days
    
    def get_equity_data(self, ticker: str) -> EquityData:
        """
        Fetch equity market data from Yahoo Finance.
        
        Args:
            ticker: Stock ticker symbol (e.g., "AAPL")
            
        Returns:
            EquityData with current price, shares, and historical prices
            
        Raises:
            ValueError: If ticker is invalid or data unavailable
        """
        try:
            stock = yf.Ticker(ticker.upper())
            
            # Get basic info
            info = stock.info
            
            # Validate that we got valid data
            if not info or info.get("regularMarketPrice") is None:
                # Try alternate price fields
                current_price = info.get("currentPrice") or info.get("previousClose")
                if current_price is None:
                    raise ValueError(f"Unable to fetch price data for ticker: {ticker}")
            else:
                current_price = info["regularMarketPrice"]
            
            # Get shares outstanding
            shares_outstanding = info.get("sharesOutstanding")
            if shares_outstanding is None:
                # Fallback: try market cap / price
                market_cap = info.get("marketCap")
                if market_cap and current_price:
                    shares_outstanding = int(market_cap / current_price)
                else:
                    raise ValueError(f"Unable to fetch shares outstanding for ticker: {ticker}")
            
            # Get historical prices for volatility calculation
            # Fetch a bit more than needed to account for missing days
            end_date = datetime.now()
            start_date = end_date - timedelta(days=int(self.historical_days * 1.5))
            
            history = stock.history(start=start_date, end=end_date)
            
            if history.empty or len(history) < 20:
                raise ValueError(f"Insufficient historical data for ticker: {ticker}")
            
            # Extract closing prices (most recent N days)
            historical_prices = history["Close"].dropna().tolist()[-self.historical_days:]
            
            if len(historical_prices) < 20:
                raise ValueError(f"Insufficient historical prices for volatility calculation: {ticker}")
            
            return EquityData(
                ticker=ticker.upper(),
                current_price=float(current_price),
                shares_outstanding=int(shares_outstanding),
                historical_prices=historical_prices
            )
            
        except Exception as e:
            if "Invalid" in str(e) or "Unable" in str(e) or "Insufficient" in str(e):
                raise
            raise ValueError(f"Error fetching equity data for {ticker}: {str(e)}")
    
    def get_debt_data(self, ticker: str) -> DebtData:
        """
        Fetch debt structure from Yahoo Finance balance sheet.
        
        Args:
            ticker: Stock ticker symbol
            
        Returns:
            DebtData with total, short-term, and long-term debt
            
        Raises:
            ValueError: If debt data unavailable
        """
        try:
            stock = yf.Ticker(ticker.upper())
            
            # Try to get balance sheet data
            balance_sheet = stock.balance_sheet
            
            total_debt = 0.0
            short_term_debt = 0.0
            long_term_debt = 0.0
            
            if balance_sheet is not None and not balance_sheet.empty:
                # Get most recent column (most recent reporting period)
                latest = balance_sheet.iloc[:, 0]
                
                # Try various field names (Yahoo Finance naming varies)
                # Total Debt
                for field in ["Total Debt", "TotalDebt", "Total Liabilities"]:
                    if field in latest.index and not np.isnan(latest[field]):
                        total_debt = float(latest[field])
                        break
                
                # Short-term debt
                for field in ["Current Debt", "CurrentDebt", "Short Long Term Debt", 
                              "Current Portion Of Long Term Debt"]:
                    if field in latest.index and not np.isnan(latest[field]):
                        short_term_debt = float(latest[field])
                        break
                
                # Long-term debt
                for field in ["Long Term Debt", "LongTermDebt", "Long Term Debt And Capital Lease Obligation"]:
                    if field in latest.index and not np.isnan(latest[field]):
                        long_term_debt = float(latest[field])
                        break
            
            # If total debt is 0 but we have components, sum them
            if total_debt == 0 and (short_term_debt > 0 or long_term_debt > 0):
                total_debt = short_term_debt + long_term_debt
            
            # Fallback: try info dict
            if total_debt == 0:
                info = stock.info
                total_debt = info.get("totalDebt", 0) or 0
                
            # If still no debt, this might be a company with no debt
            # or data isn't available - use a small non-zero value
            if total_debt == 0:
                # Check if company has any liabilities at all
                info = stock.info
                total_debt = info.get("totalDebt", 0) or 0
                if total_debt == 0:
                    # Some companies (like tech) have minimal debt
                    # Use a reasonable minimum for the model
                    total_debt = 1e6  # $1M minimum
            
            return DebtData(
                total_debt=float(total_debt),
                short_term_debt=float(short_term_debt),
                long_term_debt=float(long_term_debt)
            )
            
        except Exception as e:
            raise ValueError(f"Error fetching debt data for {ticker}: {str(e)}")
    
    def get_risk_free_rate(self, maturity_years: float = 1.0) -> float:
        """
        Get risk-free rate from Treasury yields.
        
        Uses Treasury ETFs as proxies:
        - ^IRX: 13-week T-bill rate
        - ^FVX: 5-year Treasury yield
        - ^TNX: 10-year Treasury yield
        
        Args:
            maturity_years: Desired maturity in years
            
        Returns:
            Annualized risk-free rate as decimal (e.g., 0.045 for 4.5%)
        """
        try:
            # Map maturity to Treasury ticker
            if maturity_years <= 1:
                treasury_ticker = "^IRX"  # 13-week T-bill
            elif maturity_years <= 5:
                treasury_ticker = "^FVX"  # 5-year Treasury
            else:
                treasury_ticker = "^TNX"  # 10-year Treasury
            
            treasury = yf.Ticker(treasury_ticker)
            info = treasury.info
            
            # Treasury indices are quoted in percentage points
            rate = info.get("regularMarketPrice", info.get("previousClose"))
            
            if rate is not None:
                return float(rate) / 100  # Convert from percentage to decimal
            
        except Exception:
            pass  # Fall through to default
        
        # Fallback to configured default
        return settings.default_risk_free_rate


# ==============================================================================
# Mock Data Provider (for testing)
# ==============================================================================

class MockDataProvider:
    """
    Mock data provider for testing and development.
    Returns realistic synthetic data.
    """
    
    def __init__(self):
        # Predefined mock data for common tickers
        self.mock_data = {
            "AAPL": {
                "price": 175.0,
                "shares": 15_500_000_000,
                "debt": 120_000_000_000,
                "volatility": 0.25
            },
            "TSLA": {
                "price": 250.0,
                "shares": 3_200_000_000,
                "debt": 5_000_000_000,
                "volatility": 0.55
            },
            "TEST": {  # High-risk test case
                "price": 10.0,
                "shares": 100_000_000,
                "debt": 800_000_000,
                "volatility": 0.80
            }
        }
    
    def get_equity_data(self, ticker: str) -> EquityData:
        ticker = ticker.upper()
        if ticker not in self.mock_data:
            raise ValueError(f"Mock data not available for ticker: {ticker}")
        
        data = self.mock_data[ticker]
        price = data["price"]
        vol = data["volatility"]
        
        # Generate synthetic historical prices (random walk)
        np.random.seed(42)  # Reproducible
        returns = np.random.normal(0, vol / np.sqrt(252), 252)
        prices = [price]
        for r in returns:
            prices.append(prices[-1] * np.exp(r))
        
        return EquityData(
            ticker=ticker,
            current_price=price,
            shares_outstanding=data["shares"],
            historical_prices=prices[-252:]
        )
    
    def get_debt_data(self, ticker: str) -> DebtData:
        ticker = ticker.upper()
        if ticker not in self.mock_data:
            raise ValueError(f"Mock data not available for ticker: {ticker}")
        
        debt = self.mock_data[ticker]["debt"]
        return DebtData(
            total_debt=debt,
            short_term_debt=debt * 0.2,
            long_term_debt=debt * 0.8
        )
    
    def get_risk_free_rate(self, maturity_years: float = 1.0) -> float:
        return 0.045  # Fixed 4.5%


# ==============================================================================
# Factory Function
# ==============================================================================

def get_data_provider(use_mock: bool = False) -> DataProviderProtocol:
    """
    Factory function to get the appropriate data provider.
    
    Args:
        use_mock: If True, return mock provider for testing
        
    Returns:
        Data provider instance
    """
    if use_mock:
        return MockDataProvider()
    return YFinanceDataProvider(historical_days=settings.historical_days)


# ==============================================================================
# Utility Functions
# ==============================================================================

def compute_historical_volatility(prices: list[float], annualize: bool = True) -> float:
    """
    Compute historical volatility from a price series.
    
    Uses log returns and standard deviation.
    
    Args:
        prices: List of prices (oldest to newest)
        annualize: If True, annualize the volatility
        
    Returns:
        Volatility as a decimal (e.g., 0.30 for 30%)
    """
    if len(prices) < 2:
        raise ValueError("Need at least 2 prices to compute volatility")
    
    # Compute log returns
    prices_array = np.array(prices)
    log_returns = np.log(prices_array[1:] / prices_array[:-1])
    
    # Standard deviation of returns
    volatility = np.std(log_returns, ddof=1)  # Sample std dev
    
    # Annualize (assuming daily data, 252 trading days)
    if annualize:
        volatility *= np.sqrt(252)
    
    return float(volatility)

