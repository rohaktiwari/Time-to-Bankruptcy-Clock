/**
 * TypeScript types for the Time-to-Bankruptcy Clock API
 */

/** Input parameters used in the Merton model computation */
export interface TTBInputs {
  equity_value: number;
  equity_volatility: number;
  debt_face_value: number;
  risk_free_rate: number;
  asset_value: number;
  asset_volatility: number;
}

/** A stress test scenario result */
export interface StressScenario {
  name: string;
  description: string;
  equity_volatility?: number;
  debt_face_value?: number;
  risk_free_rate?: number;
  distance_to_default: number;
  default_probability: number;
}

/** Full response from the /api/ttb endpoint */
export interface TTBResponse {
  ticker: string;
  horizon_years: number;
  distance_to_default: number;
  default_probability: number;
  risk_level: 'Low' | 'Medium' | 'High' | 'Critical';
  inputs: TTBInputs;
  stress_scenarios: StressScenario[];
}

/** Error response from the API */
export interface APIError {
  error: string;
  detail: string;
  ticker?: string;
}

/** Application state for the TTB analysis */
export interface AnalysisState {
  loading: boolean;
  error: string | null;
  data: TTBResponse | null;
}

/** Risk level color mapping */
export const RISK_COLORS: Record<string, string> = {
  Low: 'var(--color-risk-low)',
  Medium: 'var(--color-risk-medium)',
  High: 'var(--color-risk-high)',
  Critical: 'var(--color-risk-critical)',
};

/** Format large numbers with suffix */
export function formatNumber(num: number): string {
  if (num >= 1e12) return `$${(num / 1e12).toFixed(2)}T`;
  if (num >= 1e9) return `$${(num / 1e9).toFixed(2)}B`;
  if (num >= 1e6) return `$${(num / 1e6).toFixed(2)}M`;
  if (num >= 1e3) return `$${(num / 1e3).toFixed(2)}K`;
  return `$${num.toFixed(2)}`;
}

/** Format percentage */
export function formatPercent(value: number, decimals: number = 2): string {
  return `${(value * 100).toFixed(decimals)}%`;
}

/** Format percentage with smart precision for small values */
export function formatProbability(value: number): string {
  if (value < 0.0001) return '<0.01%';
  if (value < 0.001) return `${(value * 100).toFixed(3)}%`;
  if (value < 0.01) return `${(value * 100).toFixed(2)}%`;
  return `${(value * 100).toFixed(1)}%`;
}

