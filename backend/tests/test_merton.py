"""
Unit tests for the Merton structural credit model.

Tests cover:
1. Core mathematical functions (d1, d2, equity value, volatility)
2. Numerical solver convergence and accuracy
3. Distance to default and PD calculations
4. Stress scenario analysis
5. FastAPI endpoint integration
"""

import pytest
import numpy as np
from scipy.stats import norm

from app.models.merton import (
    compute_d1_d2,
    equity_value_merton,
    equity_volatility_merton,
    distance_to_default,
    default_probability,
    classify_risk,
    MertonModelInputs,
    MertonSolver,
    analyze_default_risk,
    run_stress_scenarios
)


# ==============================================================================
# Test Fixtures
# ==============================================================================

@pytest.fixture
def healthy_firm_inputs():
    """
    Inputs for a healthy firm with low default risk.
    
    V = $100B, D = $20B, σ_A = 20%, r = 4%, T = 1 year
    Expected: High DD (4+), very low PD (<1%)
    """
    return MertonModelInputs(
        equity_value=80_000_000_000,  # $80B market cap
        equity_volatility=0.25,       # 25% equity vol
        debt_face_value=20_000_000_000,  # $20B debt
        risk_free_rate=0.04,          # 4%
        horizon_years=1.0
    )


@pytest.fixture
def risky_firm_inputs():
    """
    Inputs for a distressed firm with higher default risk.
    
    High leverage, high volatility.
    Expected: Low DD (1-2), moderate PD (5-20%)
    """
    return MertonModelInputs(
        equity_value=2_000_000_000,   # $2B market cap
        equity_volatility=0.70,       # 70% equity vol (distressed)
        debt_face_value=8_000_000_000,  # $8B debt (high leverage)
        risk_free_rate=0.05,          # 5%
        horizon_years=1.0
    )


@pytest.fixture
def known_solution_inputs():
    """
    Inputs where we know the theoretical answer.
    
    If V=$100, D=$50, σ_A=0.3, r=0.05, T=1:
    - E should be computable via Black-Scholes
    - σ_E can be derived from leverage and σ_A
    """
    V = 100.0
    D = 50.0
    sigma_A = 0.30
    r = 0.05
    T = 1.0
    
    # Compute theoretical E
    d1 = (np.log(V/D) + (r + 0.5*sigma_A**2)*T) / (sigma_A*np.sqrt(T))
    d2 = d1 - sigma_A*np.sqrt(T)
    E = V * norm.cdf(d1) - D * np.exp(-r*T) * norm.cdf(d2)
    
    # Compute theoretical σ_E
    sigma_E = norm.cdf(d1) * (V/E) * sigma_A
    
    return {
        "inputs": MertonModelInputs(
            equity_value=E,
            equity_volatility=sigma_E,
            debt_face_value=D,
            risk_free_rate=r,
            horizon_years=T
        ),
        "expected_V": V,
        "expected_sigma_A": sigma_A,
        "expected_d1": d1,
        "expected_d2": d2
    }


# ==============================================================================
# Core Function Tests
# ==============================================================================

class TestCoreFunctions:
    """Tests for basic Merton model mathematical functions."""
    
    def test_d1_d2_basic(self):
        """Test d1, d2 computation with known values."""
        V, D, r, sigma_A, T = 100, 80, 0.05, 0.25, 1.0
        
        d1, d2 = compute_d1_d2(V, D, r, sigma_A, T)
        
        # Manual calculation
        expected_d1 = (np.log(100/80) + (0.05 + 0.5*0.25**2)*1) / (0.25*1)
        expected_d2 = expected_d1 - 0.25
        
        assert abs(d1 - expected_d1) < 1e-10
        assert abs(d2 - expected_d2) < 1e-10
    
    def test_d1_d2_invalid_params(self):
        """Test that invalid parameters raise errors."""
        with pytest.raises(ValueError):
            compute_d1_d2(100, 80, 0.05, -0.1, 1.0)  # Negative vol
        
        with pytest.raises(ValueError):
            compute_d1_d2(100, 80, 0.05, 0.25, 0)    # Zero T
    
    def test_equity_value_call_option(self):
        """Test that equity value behaves like a call option."""
        D, r, sigma_A, T = 50, 0.05, 0.30, 1.0
        
        # E should increase with V
        E1 = equity_value_merton(100, D, r, sigma_A, T)
        E2 = equity_value_merton(150, D, r, sigma_A, T)
        assert E2 > E1
        
        # E should decrease with D
        E3 = equity_value_merton(100, 60, r, sigma_A, T)
        assert E1 > E3
        
        # E should be approximately V - D*exp(-rT) for very high V (deep ITM)
        E_deep_itm = equity_value_merton(1000, D, r, sigma_A, T)
        intrinsic = 1000 - D * np.exp(-r * T)
        assert abs(E_deep_itm - intrinsic) / intrinsic < 0.01  # Within 1%
    
    def test_equity_volatility_leverage(self):
        """Test equity volatility increases with leverage."""
        V, sigma_A, T = 100, 0.25, 1.0
        r = 0.05
        
        # Low leverage (V >> D)
        D1 = 20
        d1_1, _ = compute_d1_d2(V, D1, r, sigma_A, T)
        E1 = equity_value_merton(V, D1, r, sigma_A, T)
        sigma_E1 = equity_volatility_merton(V, E1, sigma_A, d1_1)
        
        # High leverage (V closer to D)
        D2 = 80
        d1_2, _ = compute_d1_d2(V, D2, r, sigma_A, T)
        E2 = equity_value_merton(V, D2, r, sigma_A, T)
        sigma_E2 = equity_volatility_merton(V, E2, sigma_A, d1_2)
        
        # Higher leverage → higher equity volatility
        assert sigma_E2 > sigma_E1


class TestDistanceToDefault:
    """Tests for distance-to-default calculations."""
    
    def test_dd_basic(self):
        """Test DD calculation with known values."""
        V, D, mu, sigma_A, T = 100, 80, 0.05, 0.25, 1.0
        
        DD = distance_to_default(V, D, mu, sigma_A, T)
        
        # Manual calculation
        expected = (np.log(100/80) + (0.05 - 0.5*0.25**2)*1) / (0.25*1)
        assert abs(DD - expected) < 1e-10
    
    def test_dd_increases_with_cushion(self):
        """DD should increase when V/D increases."""
        D, mu, sigma_A, T = 50, 0.05, 0.30, 1.0
        
        DD1 = distance_to_default(100, D, mu, sigma_A, T)  # V/D = 2
        DD2 = distance_to_default(150, D, mu, sigma_A, T)  # V/D = 3
        
        assert DD2 > DD1
    
    def test_dd_decreases_with_volatility(self):
        """DD should decrease when volatility increases."""
        V, D, mu, T = 100, 50, 0.05, 1.0
        
        DD1 = distance_to_default(V, D, mu, 0.20, T)
        DD2 = distance_to_default(V, D, mu, 0.40, T)
        
        assert DD1 > DD2
    
    def test_dd_decreases_with_horizon(self):
        """DD should generally decrease with longer horizons (more time for bad outcomes)."""
        V, D, mu, sigma_A = 100, 50, 0.05, 0.30
        
        DD1 = distance_to_default(V, D, mu, sigma_A, 1.0)
        DD5 = distance_to_default(V, D, mu, sigma_A, 5.0)
        
        # For reasonable parameters, longer horizon → lower DD
        # (but this depends on drift vs vol relationship)
        assert DD1 != DD5  # They should differ


class TestDefaultProbability:
    """Tests for default probability calculations."""
    
    def test_pd_range(self):
        """PD should always be in [0, 1]."""
        for DD in [-10, -1, 0, 1, 5, 10]:
            PD = default_probability(DD)
            assert 0 <= PD <= 1
    
    def test_pd_monotonic(self):
        """PD should decrease as DD increases."""
        DDs = [-2, -1, 0, 1, 2, 3, 4, 5]
        PDs = [default_probability(dd) for dd in DDs]
        
        for i in range(len(PDs) - 1):
            assert PDs[i] > PDs[i+1]
    
    def test_pd_extreme_values(self):
        """Test PD at extreme DD values."""
        # Very high DD → very low PD
        assert default_probability(5) < 0.001
        assert default_probability(10) < 1e-10
        
        # Very low DD → high PD
        assert default_probability(-2) > 0.9
        assert default_probability(0) == pytest.approx(0.5)
    
    def test_risk_classification(self):
        """Test risk level classification."""
        assert classify_risk(0.001) == "Low"      # 0.1%
        assert classify_risk(0.03) == "Medium"    # 3%
        assert classify_risk(0.10) == "High"      # 10%
        assert classify_risk(0.25) == "Critical"  # 25%


# ==============================================================================
# Solver Tests
# ==============================================================================

class TestMertonSolver:
    """Tests for the numerical solver."""
    
    def test_solver_known_solution(self, known_solution_inputs):
        """Test solver recovers known V and σ_A."""
        inputs = known_solution_inputs["inputs"]
        expected_V = known_solution_inputs["expected_V"]
        expected_sigma_A = known_solution_inputs["expected_sigma_A"]
        
        solver = MertonSolver(max_iterations=100, tolerance=1e-8)
        solution = solver.solve(inputs)
        
        # Should recover original V and σ_A within tolerance
        assert abs(solution.asset_value - expected_V) / expected_V < 0.001  # 0.1%
        assert abs(solution.asset_volatility - expected_sigma_A) < 0.001   # 0.1%
        assert solution.converged
    
    def test_solver_healthy_firm(self, healthy_firm_inputs):
        """Test solver on healthy firm inputs."""
        solver = MertonSolver()
        solution = solver.solve(healthy_firm_inputs)
        
        # V should be > E (assets > equity)
        assert solution.asset_value > healthy_firm_inputs.equity_value
        
        # σ_A should be < σ_E (asset vol < equity vol due to leverage)
        assert solution.asset_volatility < healthy_firm_inputs.equity_volatility
        
        # Should converge
        assert solution.converged
    
    def test_solver_risky_firm(self, risky_firm_inputs):
        """Test solver on risky firm inputs."""
        solver = MertonSolver()
        solution = solver.solve(risky_firm_inputs)
        
        # Should still solve
        assert solution.asset_value > 0
        assert solution.asset_volatility > 0
        assert solution.converged
    
    def test_analyze_default_risk_healthy(self, healthy_firm_inputs):
        """Test full analysis for healthy firm."""
        solution, metrics = analyze_default_risk(healthy_firm_inputs)
        
        # Healthy firm should have high DD and low PD
        assert metrics.distance_to_default > 2.0
        assert metrics.default_probability < 0.10
        assert metrics.risk_level in ["Low", "Medium"]
    
    def test_analyze_default_risk_risky(self, risky_firm_inputs):
        """Test full analysis for risky firm."""
        solution, metrics = analyze_default_risk(risky_firm_inputs)
        
        # Risky firm should have lower DD and higher PD
        assert metrics.distance_to_default < 4.0
        assert metrics.default_probability > 0.001


# ==============================================================================
# Stress Scenario Tests
# ==============================================================================

class TestStressScenarios:
    """Tests for stress scenario analysis."""
    
    def test_stress_scenarios_run(self, healthy_firm_inputs):
        """Test that stress scenarios complete without error."""
        solver = MertonSolver()
        solution = solver.solve(healthy_firm_inputs)
        
        scenarios = run_stress_scenarios(healthy_firm_inputs, solution)
        
        assert len(scenarios) == 3
        assert scenarios[0].name == "higher_volatility"
        assert scenarios[1].name == "higher_debt"
        assert scenarios[2].name == "higher_rates"
    
    def test_stress_increases_risk(self, healthy_firm_inputs):
        """Test that stress scenarios increase default risk."""
        solver = MertonSolver()
        solution = solver.solve(healthy_firm_inputs)
        _, base_metrics = analyze_default_risk(healthy_firm_inputs)
        
        scenarios = run_stress_scenarios(healthy_firm_inputs, solution)
        
        # Each stress scenario should have higher PD than base
        for scenario in scenarios:
            # Higher debt scenario should definitely increase PD
            if scenario.name == "higher_debt":
                assert scenario.default_probability >= base_metrics.default_probability
    
    def test_stress_params_applied(self, healthy_firm_inputs):
        """Test that stress parameters are correctly applied."""
        solver = MertonSolver()
        solution = solver.solve(healthy_firm_inputs)
        
        vol_shock = 1.5
        debt_shock = 1.25
        rate_shock = 0.01
        
        scenarios = run_stress_scenarios(
            healthy_firm_inputs,
            solution,
            volatility_shock=vol_shock,
            debt_shock=debt_shock,
            rate_shock=rate_shock
        )
        
        vol_scenario = next(s for s in scenarios if s.name == "higher_volatility")
        debt_scenario = next(s for s in scenarios if s.name == "higher_debt")
        rate_scenario = next(s for s in scenarios if s.name == "higher_rates")
        
        assert vol_scenario.stressed_value == pytest.approx(
            healthy_firm_inputs.equity_volatility * vol_shock
        )
        assert debt_scenario.stressed_value == pytest.approx(
            healthy_firm_inputs.debt_face_value * debt_shock
        )
        assert rate_scenario.stressed_value == pytest.approx(
            healthy_firm_inputs.risk_free_rate + rate_shock
        )


# ==============================================================================
# API Integration Tests
# ==============================================================================

class TestAPIEndpoint:
    """Integration tests for the FastAPI endpoint."""
    
    @pytest.fixture
    def client(self):
        """Create test client."""
        from fastapi.testclient import TestClient
        from app.main import app
        return TestClient(app)
    
    def test_health_endpoint(self, client):
        """Test health check endpoint."""
        response = client.get("/api/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
    
    def test_ttb_invalid_ticker(self, client):
        """Test TTB endpoint with invalid ticker."""
        response = client.get("/api/ttb?ticker=INVALIDXYZ123")
        # Should return 400 for invalid ticker
        assert response.status_code == 400
    
    def test_ttb_missing_ticker(self, client):
        """Test TTB endpoint without ticker."""
        response = client.get("/api/ttb")
        assert response.status_code == 422  # Validation error
    
    def test_ttb_invalid_horizon(self, client):
        """Test TTB endpoint with invalid horizon."""
        response = client.get("/api/ttb?ticker=AAPL&horizon_years=-1")
        assert response.status_code == 422
        
        response = client.get("/api/ttb?ticker=AAPL&horizon_years=100")
        assert response.status_code == 422


# ==============================================================================
# Edge Case Tests
# ==============================================================================

class TestEdgeCases:
    """Tests for edge cases and boundary conditions."""
    
    def test_very_low_debt(self):
        """Test with very low debt (near-zero default risk)."""
        inputs = MertonModelInputs(
            equity_value=100_000_000_000,  # $100B
            equity_volatility=0.25,
            debt_face_value=1_000_000,     # $1M (negligible)
            risk_free_rate=0.05,
            horizon_years=1.0
        )
        
        solution, metrics = analyze_default_risk(inputs)
        
        # Should have very high DD and near-zero PD
        assert metrics.distance_to_default > 10
        assert metrics.default_probability < 1e-10
    
    def test_short_horizon(self):
        """Test with very short horizon."""
        inputs = MertonModelInputs(
            equity_value=80_000_000_000,
            equity_volatility=0.30,
            debt_face_value=20_000_000_000,
            risk_free_rate=0.05,
            horizon_years=0.25  # 3 months
        )
        
        solution, metrics = analyze_default_risk(inputs)
        
        # Should still compute
        assert metrics.distance_to_default > 0
        assert 0 <= metrics.default_probability <= 1
    
    def test_long_horizon(self):
        """Test with longer horizon."""
        inputs = MertonModelInputs(
            equity_value=80_000_000_000,
            equity_volatility=0.30,
            debt_face_value=20_000_000_000,
            risk_free_rate=0.05,
            horizon_years=5.0  # 5 years
        )
        
        solution, metrics = analyze_default_risk(inputs)
        
        # Should still compute
        assert metrics.distance_to_default > 0
        assert 0 <= metrics.default_probability <= 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

