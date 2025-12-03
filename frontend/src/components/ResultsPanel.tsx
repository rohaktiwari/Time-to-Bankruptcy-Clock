import { TTBResponse, formatNumber, formatPercent, formatProbability, RISK_COLORS } from '../types';
import './ResultsPanel.css';

interface ResultsPanelProps {
  data: TTBResponse;
}

export default function ResultsPanel({ data }: ResultsPanelProps) {
  const riskColor = RISK_COLORS[data.risk_level];
  
  return (
    <div className="results-panel">
      {/* Header with ticker */}
      <div className="panel-header">
        <div className="ticker-badge">
          <span className="ticker-symbol">${data.ticker}</span>
          <span
            className="risk-badge"
            style={{ background: riskColor }}
          >
            {data.risk_level} Risk
          </span>
        </div>
        <span className="horizon-label">
          {data.horizon_years} Year Horizon
        </span>
      </div>

      {/* Primary metrics */}
      <div className="primary-metrics">
        <div className="metric-card dd-card">
          <div className="metric-label">Distance to Default</div>
          <div className="metric-value">
            <span className="metric-number">{data.distance_to_default.toFixed(2)}</span>
            <span className="metric-unit">σ</span>
          </div>
          <div className="metric-subtext">
            {data.distance_to_default > 3 && 'Well above default threshold'}
            {data.distance_to_default > 2 && data.distance_to_default <= 3 && 'Adequate safety margin'}
            {data.distance_to_default > 1 && data.distance_to_default <= 2 && 'Elevated risk zone'}
            {data.distance_to_default <= 1 && 'Danger zone — close to default'}
          </div>
        </div>

        <div className="metric-card pd-card">
          <div className="metric-label">Default Probability</div>
          <div className="metric-value" style={{ color: riskColor }}>
            <span className="metric-number">{formatProbability(data.default_probability)}</span>
          </div>
          <div className="metric-subtext">
            Estimated over {data.horizon_years} year{data.horizon_years > 1 ? 's' : ''}
          </div>
        </div>
      </div>

      {/* Input parameters table */}
      <div className="inputs-section">
        <h4 className="section-title">Model Inputs & Outputs</h4>
        <div className="inputs-grid">
          <div className="input-row">
            <span className="input-label">Equity Value (E)</span>
            <span className="input-value">{formatNumber(data.inputs.equity_value)}</span>
          </div>
          <div className="input-row">
            <span className="input-label">Equity Volatility (σ_E)</span>
            <span className="input-value">{formatPercent(data.inputs.equity_volatility)}</span>
          </div>
          <div className="input-row">
            <span className="input-label">Debt Face Value (D)</span>
            <span className="input-value">{formatNumber(data.inputs.debt_face_value)}</span>
          </div>
          <div className="input-row">
            <span className="input-label">Risk-Free Rate (r)</span>
            <span className="input-value">{formatPercent(data.inputs.risk_free_rate)}</span>
          </div>
          <div className="input-row highlight">
            <span className="input-label">Asset Value (V)</span>
            <span className="input-value solved">{formatNumber(data.inputs.asset_value)}</span>
          </div>
          <div className="input-row highlight">
            <span className="input-label">Asset Volatility (σ_A)</span>
            <span className="input-value solved">{formatPercent(data.inputs.asset_volatility)}</span>
          </div>
        </div>
      </div>

      {/* Leverage ratio */}
      <div className="leverage-section">
        <div className="leverage-bar">
          <div className="leverage-label">Debt / Asset Ratio</div>
          <div className="leverage-value">
            {((data.inputs.debt_face_value / data.inputs.asset_value) * 100).toFixed(1)}%
          </div>
        </div>
        <div className="leverage-visual">
          <div 
            className="leverage-fill"
            style={{ 
              width: `${Math.min((data.inputs.debt_face_value / data.inputs.asset_value) * 100, 100)}%`,
              background: riskColor
            }}
          />
        </div>
      </div>
    </div>
  );
}

