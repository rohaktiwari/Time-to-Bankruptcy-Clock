"""
Merton Structural Credit Model Implementation

The Merton model (1974) treats firm equity as a European call option on the firm's
assets with strike price equal to the face value of debt.

Key insight: Shareholders have the right to "buy" the firm's assets by paying off
debt at maturity. If V < D, shareholders default (walk away).

This module implements:
1. Black-Scholes-Merton equity valuation
2. Numerical solver to infer V and σ_A from observed equity data
3. Distance-to-Default (DD) calculation
4. Default probability (PD) calculation
5. Stress scenario analysis

Mathematical Framework:
----------------------
Firm asset value V(t) follows geometric Brownian motion:
    dV = μV dt + σ_A V dW

Equity E is a call option on V:
    E = V·N(d₁) - D·exp(-rT)·N(d₂)
    
where:
    d₁ = [ln(V/D) + (r + 0.5σ_A²)T] / (σ_A√T)
    d₂ = d₁ - σ_A√T

Equity volatility relationship (from Itô's lemma):
    σ_E = (∂E/∂V)·(V/E)·σ_A = N(d₁)·(V/E)·σ_A

Distance to Default:
    DD = [ln(V/D) + (μ - 0.5σ_A²)T] / (σ_A√T)

Default Probability:
    PD = N(-DD)
"""

import numpy as np
from scipy.stats import norm
from scipy.optimize import fsolve, root
from dataclasses import dataclass
from typing import Tuple, Optional

from app.core.config import settings


# ==============================================================================
# Data Classes
# ==============================================================================

@dataclass
class MertonModelInputs:
    """Inputs required for Merton model calculation."""
    equity_value: float         # E: Observed equity value (market cap)
    equity_volatility: float    # σ_E: Historical equity volatility (annualized)
    debt_face_value: float      # D: Face value of debt (default barrier)
    risk_free_rate: float       # r: Risk-free interest rate
    horizon_years: float        # T: Time horizon in years


@dataclass
class MertonModelSolution:
    """Solution from the Merton model solver."""
    asset_value: float          # V: Implied firm asset value
    asset_volatility: float     # σ_A: Implied asset volatility
    d1: float                   # Black-Scholes d1 parameter
    d2: float                   # Black-Scholes d2 parameter
    equity_delta: float         # ∂E/∂V = N(d1) (option delta)
    iterations: int             # Number of solver iterations
    converged: bool             # Whether solver converged
    residual_norm: float        # Final residual norm


@dataclass
class DefaultRiskMetrics:
    """Computed default risk metrics."""
    distance_to_default: float  # DD in σ units
    default_probability: float  # PD as probability [0, 1]
    risk_level: str             # Classification: Low/Medium/High/Critical


# ==============================================================================
# Core Merton Model Functions
# ==============================================================================

def compute_d1_d2(
    V: float,
    D: float,
    r: float,
    sigma_A: float,
    T: float
) -> Tuple[float, float]:
    """
    Compute Black-Scholes d1 and d2 parameters.
    
    Args:
        V: Firm asset value
        D: Debt face value (strike)
        r: Risk-free rate
        sigma_A: Asset volatility
        T: Time to maturity
        
    Returns:
        Tuple of (d1, d2)
    """
    if T <= 0 or sigma_A <= 0 or V <= 0 or D <= 0:
        raise ValueError("Invalid parameters: T, σ_A, V, D must be positive")
    
    sqrt_T = np.sqrt(T)
    d1 = (np.log(V / D) + (r + 0.5 * sigma_A**2) * T) / (sigma_A * sqrt_T)
    d2 = d1 - sigma_A * sqrt_T
    
    return d1, d2


def equity_value_merton(
    V: float,
    D: float,
    r: float,
    sigma_A: float,
    T: float
) -> float:
    """
    Compute equity value using Merton model (Black-Scholes call).
    
    E = V·N(d₁) - D·exp(-rT)·N(d₂)
    
    Args:
        V: Firm asset value
        D: Debt face value
        r: Risk-free rate
        sigma_A: Asset volatility
        T: Time to maturity
        
    Returns:
        Theoretical equity value E
    """
    d1, d2 = compute_d1_d2(V, D, r, sigma_A, T)
    
    E = V * norm.cdf(d1) - D * np.exp(-r * T) * norm.cdf(d2)
    
    return E


def equity_volatility_merton(
    V: float,
    E: float,
    sigma_A: float,
    d1: float
) -> float:
    """
    Compute implied equity volatility from asset volatility.
    
    From Itô's lemma applied to equity as a function of V:
    σ_E = N(d₁)·(V/E)·σ_A
    
    Args:
        V: Firm asset value
        E: Equity value
        sigma_A: Asset volatility
        d1: Black-Scholes d1 parameter
        
    Returns:
        Implied equity volatility σ_E
    """
    if E <= 0:
        raise ValueError("Equity value must be positive")
    
    delta = norm.cdf(d1)  # N(d1) = equity delta
    sigma_E = delta * (V / E) * sigma_A
    
    return sigma_E


def distance_to_default(
    V: float,
    D: float,
    mu: float,
    sigma_A: float,
    T: float
) -> float:
    """
    Compute Distance to Default (DD).
    
    DD = [ln(V/D) + (μ - 0.5σ_A²)T] / (σ_A√T)
    
    Note: Under risk-neutral measure, μ = r (risk-free rate).
    Under physical measure, μ might include equity risk premium.
    
    Args:
        V: Firm asset value
        D: Debt face value (default barrier)
        mu: Drift rate (often set to r)
        sigma_A: Asset volatility
        T: Time horizon
        
    Returns:
        Distance to default in standard deviations (σ units)
    """
    if T <= 0 or sigma_A <= 0:
        raise ValueError("T and σ_A must be positive")
    
    sqrt_T = np.sqrt(T)
    DD = (np.log(V / D) + (mu - 0.5 * sigma_A**2) * T) / (sigma_A * sqrt_T)
    
    return DD


def default_probability(DD: float) -> float:
    """
    Compute probability of default from Distance to Default.
    
    PD = N(-DD) = probability that asset value falls below debt
    
    Args:
        DD: Distance to default
        
    Returns:
        Default probability in [0, 1]
    """
    return float(norm.cdf(-DD))


def classify_risk(pd: float) -> str:
    """
    Classify default risk based on probability.
    
    Args:
        pd: Default probability
        
    Returns:
        Risk classification string
    """
    if pd < 0.01:  # < 1%
        return "Low"
    elif pd < 0.05:  # 1-5%
        return "Medium"
    elif pd < 0.15:  # 5-15%
        return "High"
    else:  # > 15%
        return "Critical"


# ==============================================================================
# Numerical Solver
# ==============================================================================

class MertonSolver:
    """
    Numerical solver for the Merton model.
    
    Solves the system of two equations:
    1. E(V, σ_A) = E_obs  (observed equity value)
    2. σ_E(V, σ_A) = σ_E_obs  (observed equity volatility)
    
    Uses scipy's root-finding algorithms with careful handling of
    initial guesses and convergence.
    """
    
    def __init__(
        self,
        max_iterations: int = 100,
        tolerance: float = 1e-8,
        method: str = "hybr"
    ):
        """
        Initialize solver.
        
        Args:
            max_iterations: Maximum solver iterations
            tolerance: Convergence tolerance
            method: scipy.optimize.root method ('hybr', 'lm', 'broyden1', etc.)
        """
        self.max_iterations = max_iterations
        self.tolerance = tolerance
        self.method = method
        self._iteration_count = 0
    
    def _equations(
        self,
        x: np.ndarray,
        E_obs: float,
        sigma_E_obs: float,
        D: float,
        r: float,
        T: float
    ) -> np.ndarray:
        """
        System of equations to solve.
        
        f1(V, σ_A) = E(V, σ_A) - E_obs = 0
        f2(V, σ_A) = σ_E(V, σ_A) - σ_E_obs = 0
        
        Args:
            x: [V, sigma_A] - unknowns
            E_obs: Observed equity value
            sigma_E_obs: Observed equity volatility
            D: Debt face value
            r: Risk-free rate
            T: Time horizon
            
        Returns:
            Array of residuals [f1, f2]
        """
        V, sigma_A = x
        
        # Ensure positive values
        if V <= 0 or sigma_A <= 0:
            return np.array([1e10, 1e10])
        
        try:
            # Compute theoretical equity value
            d1, d2 = compute_d1_d2(V, D, r, sigma_A, T)
            E_theory = equity_value_merton(V, D, r, sigma_A, T)
            
            # Compute theoretical equity volatility
            sigma_E_theory = equity_volatility_merton(V, E_theory, sigma_A, d1)
            
            # Residuals (normalized for better conditioning)
            f1 = (E_theory - E_obs) / E_obs
            f2 = (sigma_E_theory - sigma_E_obs) / sigma_E_obs
            
            return np.array([f1, f2])
            
        except Exception:
            return np.array([1e10, 1e10])
    
    def _get_initial_guess(
        self,
        E_obs: float,
        sigma_E_obs: float,
        D: float
    ) -> Tuple[float, float]:
        """
        Compute reasonable initial guesses for V and σ_A.
        
        Initial guesses:
        - V ≈ E + D (asset value is equity plus debt)
        - σ_A ≈ σ_E * E / V (leverage-adjusted volatility)
        
        Args:
            E_obs: Observed equity value
            sigma_E_obs: Observed equity volatility
            D: Debt face value
            
        Returns:
            Tuple of (V_initial, sigma_A_initial)
        """
        # V is approximately equity plus debt
        V_init = E_obs + D
        
        # Asset volatility is equity volatility adjusted for leverage
        # σ_A ≈ σ_E * (E / V) since N(d1) ≈ 1 for healthy firms
        leverage_ratio = E_obs / V_init
        sigma_A_init = sigma_E_obs * leverage_ratio
        
        # Clamp to reasonable bounds
        sigma_A_init = max(0.01, min(sigma_A_init, 2.0))
        
        return V_init, sigma_A_init
    
    def solve(self, inputs: MertonModelInputs) -> MertonModelSolution:
        """
        Solve the Merton model for asset value and volatility.
        
        Args:
            inputs: MertonModelInputs with observed data
            
        Returns:
            MertonModelSolution with solved values
            
        Raises:
            ValueError: If solver fails to converge
        """
        E_obs = inputs.equity_value
        sigma_E_obs = inputs.equity_volatility
        D = inputs.debt_face_value
        r = inputs.risk_free_rate
        T = inputs.horizon_years
        
        # Get initial guess
        V_init, sigma_A_init = self._get_initial_guess(E_obs, sigma_E_obs, D)
        x0 = np.array([V_init, sigma_A_init])
        
        # Solve the system
        result = root(
            self._equations,
            x0,
            args=(E_obs, sigma_E_obs, D, r, T),
            method=self.method,
            tol=self.tolerance,
            options={"maxfev": self.max_iterations}
        )
        
        V_solved = result.x[0]
        sigma_A_solved = result.x[1]
        converged = result.success
        
        # Compute d1, d2 with solved values
        d1, d2 = compute_d1_d2(V_solved, D, r, sigma_A_solved, T)
        
        # Validate solution
        if V_solved <= 0 or sigma_A_solved <= 0:
            raise ValueError(
                f"Solver produced invalid values: V={V_solved:.2e}, σ_A={sigma_A_solved:.4f}. "
                "This may indicate problematic input data."
            )
        
        if not converged:
            residual = np.linalg.norm(result.fun)
            if residual > 0.01:  # 1% tolerance for "soft" failures
                raise ValueError(
                    f"Solver did not converge. Residual norm: {residual:.6f}. "
                    f"Message: {result.message}"
                )
        
        return MertonModelSolution(
            asset_value=float(V_solved),
            asset_volatility=float(sigma_A_solved),
            d1=float(d1),
            d2=float(d2),
            equity_delta=float(norm.cdf(d1)),
            iterations=result.nfev,
            converged=converged,
            residual_norm=float(np.linalg.norm(result.fun))
        )


# ==============================================================================
# Complete Analysis Function
# ==============================================================================

def analyze_default_risk(
    inputs: MertonModelInputs,
    solver: Optional[MertonSolver] = None
) -> Tuple[MertonModelSolution, DefaultRiskMetrics]:
    """
    Complete default risk analysis using the Merton model.
    
    Args:
        inputs: Model inputs
        solver: Optional pre-configured solver
        
    Returns:
        Tuple of (solution, risk_metrics)
    """
    if solver is None:
        solver = MertonSolver(
            max_iterations=settings.solver_max_iterations,
            tolerance=settings.solver_tolerance
        )
    
    # Solve for V and σ_A
    solution = solver.solve(inputs)
    
    # Compute distance to default
    # Using r as drift (risk-neutral assumption)
    DD = distance_to_default(
        V=solution.asset_value,
        D=inputs.debt_face_value,
        mu=inputs.risk_free_rate,  # Risk-neutral drift
        sigma_A=solution.asset_volatility,
        T=inputs.horizon_years
    )
    
    # Compute default probability
    PD = default_probability(DD)
    
    # Classify risk
    risk_level = classify_risk(PD)
    
    return solution, DefaultRiskMetrics(
        distance_to_default=DD,
        default_probability=PD,
        risk_level=risk_level
    )


# ==============================================================================
# Stress Scenarios
# ==============================================================================

@dataclass
class StressScenarioResult:
    """Result of a stress scenario analysis."""
    name: str
    description: str
    modified_param: str
    original_value: float
    stressed_value: float
    distance_to_default: float
    default_probability: float
    risk_level: str


def run_stress_scenarios(
    inputs: MertonModelInputs,
    base_solution: MertonModelSolution,
    volatility_shock: float = 1.5,  # 50% increase
    debt_shock: float = 1.25,       # 25% increase
    rate_shock: float = 0.01        # 100 bps increase
) -> list[StressScenarioResult]:
    """
    Run stress scenarios and compute DD/PD under each.
    
    Scenarios:
    1. Higher volatility: σ_E × volatility_shock
    2. Higher debt: D × debt_shock
    3. Higher rates: r + rate_shock
    
    Args:
        inputs: Original model inputs
        base_solution: Solution from base case
        volatility_shock: Volatility multiplier
        debt_shock: Debt multiplier
        rate_shock: Rate increase (absolute)
        
    Returns:
        List of stress scenario results
    """
    scenarios = []
    solver = MertonSolver()
    
    # Scenario 1: Higher Volatility
    try:
        stressed_inputs = MertonModelInputs(
            equity_value=inputs.equity_value,
            equity_volatility=inputs.equity_volatility * volatility_shock,
            debt_face_value=inputs.debt_face_value,
            risk_free_rate=inputs.risk_free_rate,
            horizon_years=inputs.horizon_years
        )
        _, metrics = analyze_default_risk(stressed_inputs, solver)
        
        scenarios.append(StressScenarioResult(
            name="higher_volatility",
            description=f"Equity volatility increased {(volatility_shock-1)*100:.0f}%",
            modified_param="equity_volatility",
            original_value=inputs.equity_volatility,
            stressed_value=inputs.equity_volatility * volatility_shock,
            distance_to_default=metrics.distance_to_default,
            default_probability=metrics.default_probability,
            risk_level=metrics.risk_level
        ))
    except Exception as e:
        # If stress scenario fails, report with worst-case values
        scenarios.append(StressScenarioResult(
            name="higher_volatility",
            description=f"Equity volatility increased {(volatility_shock-1)*100:.0f}% (solve failed)",
            modified_param="equity_volatility",
            original_value=inputs.equity_volatility,
            stressed_value=inputs.equity_volatility * volatility_shock,
            distance_to_default=0.0,
            default_probability=0.5,
            risk_level="Critical"
        ))
    
    # Scenario 2: Higher Debt
    # For debt shock, we use the base solution's V and σ_A but increase D
    D_stressed = inputs.debt_face_value * debt_shock
    DD_debt = distance_to_default(
        V=base_solution.asset_value,
        D=D_stressed,
        mu=inputs.risk_free_rate,
        sigma_A=base_solution.asset_volatility,
        T=inputs.horizon_years
    )
    PD_debt = default_probability(DD_debt)
    
    scenarios.append(StressScenarioResult(
        name="higher_debt",
        description=f"Debt increased {(debt_shock-1)*100:.0f}%",
        modified_param="debt_face_value",
        original_value=inputs.debt_face_value,
        stressed_value=D_stressed,
        distance_to_default=DD_debt,
        default_probability=PD_debt,
        risk_level=classify_risk(PD_debt)
    ))
    
    # Scenario 3: Higher Rates
    r_stressed = inputs.risk_free_rate + rate_shock
    DD_rate = distance_to_default(
        V=base_solution.asset_value,
        D=inputs.debt_face_value,
        mu=r_stressed,
        sigma_A=base_solution.asset_volatility,
        T=inputs.horizon_years
    )
    PD_rate = default_probability(DD_rate)
    
    scenarios.append(StressScenarioResult(
        name="higher_rates",
        description=f"Risk-free rate increased {rate_shock*10000:.0f} bps",
        modified_param="risk_free_rate",
        original_value=inputs.risk_free_rate,
        stressed_value=r_stressed,
        distance_to_default=DD_rate,
        default_probability=PD_rate,
        risk_level=classify_risk(PD_rate)
    ))
    
    return scenarios

