import { useState, useCallback } from 'react';
import { TTBResponse, AnalysisState } from './types';
import TickerForm from './components/TickerForm';
import ResultsPanel from './components/ResultsPanel';
import ClockGauge from './components/ClockGauge';
import PDSensitivityChart from './components/PDSensitivityChart';
import './App.css';

function App() {
  const [state, setState] = useState<AnalysisState>({
    loading: false,
    error: null,
    data: null,
  });

  const fetchAnalysis = useCallback(async (ticker: string, horizonYears: number) => {
    setState({ loading: true, error: null, data: null });

    try {
      const response = await fetch(
        `/api/ttb?ticker=${encodeURIComponent(ticker)}&horizon_years=${horizonYears}`
      );

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail?.detail || errorData.detail || 'Analysis failed');
      }

      const data: TTBResponse = await response.json();
      setState({ loading: false, error: null, data });
    } catch (err) {
      setState({
        loading: false,
        error: err instanceof Error ? err.message : 'An unexpected error occurred',
        data: null,
      });
    }
  }, []);

  return (
    <div className="app">
      {/* Header */}
      <header className="app-header">
        <div className="header-content">
          <div className="logo">
            <svg className="logo-icon" viewBox="0 0 100 100" fill="none">
              <circle cx="50" cy="50" r="42" stroke="currentColor" strokeWidth="4" />
              <circle cx="50" cy="50" r="34" stroke="currentColor" strokeWidth="1" opacity="0.4" />
              <line
                x1="50" y1="50" x2="50" y2="22"
                stroke="var(--color-accent-magenta)"
                strokeWidth="3"
                strokeLinecap="round"
              />
              <line
                x1="50" y1="50" x2="72" y2="50"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                opacity="0.6"
              />
              <circle cx="50" cy="50" r="4" fill="var(--color-accent-magenta)" />
            </svg>
            <h1 className="logo-text">
              Time-to-Bankruptcy<span className="logo-accent">Clock</span>
            </h1>
          </div>
          <p className="tagline">
            Merton Structural Credit Model • Default Risk Estimation
          </p>
        </div>
      </header>

      {/* Main content */}
      <main className="app-main">
        {/* Input section */}
        <section className="input-section">
          <TickerForm onSubmit={fetchAnalysis} isLoading={state.loading} />
        </section>

        {/* Results section */}
        {state.loading && (
          <section className="loading-section">
            <div className="loading-spinner">
              <div className="spinner-ring" />
              <span className="loading-text">Analyzing default risk...</span>
            </div>
          </section>
        )}

        {state.error && (
          <section className="error-section animate-slide-in">
            <div className="error-card">
              <div className="error-icon">⚠</div>
              <h3>Analysis Failed</h3>
              <p>{state.error}</p>
            </div>
          </section>
        )}

        {state.data && !state.loading && (
          <section className="results-section animate-slide-in">
            {/* Primary metrics row */}
            <div className="results-primary">
              <ClockGauge
                defaultProbability={state.data.default_probability}
                riskLevel={state.data.risk_level}
                horizonYears={state.data.horizon_years}
              />
              <ResultsPanel data={state.data} />
            </div>

            {/* Stress scenarios */}
            <div className="results-secondary">
              <PDSensitivityChart
                baseDD={state.data.distance_to_default}
                basePD={state.data.default_probability}
                scenarios={state.data.stress_scenarios}
              />
            </div>
          </section>
        )}

        {/* Empty state */}
        {!state.data && !state.loading && !state.error && (
          <section className="empty-section">
            <div className="empty-state">
              <div className="empty-icon">📊</div>
              <h3>Enter a Ticker to Begin</h3>
              <p>
                Analyze default risk for any publicly traded company using the
                Merton structural credit model.
              </p>
              <div className="example-tickers">
                <span className="label">Try:</span>
                <button onClick={() => fetchAnalysis('AAPL', 1)} className="ticker-chip">AAPL</button>
                <button onClick={() => fetchAnalysis('TSLA', 1)} className="ticker-chip">TSLA</button>
                <button onClick={() => fetchAnalysis('MSFT', 1)} className="ticker-chip">MSFT</button>
                <button onClick={() => fetchAnalysis('JPM', 1)} className="ticker-chip">JPM</button>
              </div>
            </div>
          </section>
        )}
      </main>

      {/* Footer */}
      <footer className="app-footer">
        <div className="footer-content">
          <p className="disclaimer">
            ⚠️ For educational purposes only. Not financial advice. The Merton model
            has limitations and may not accurately predict actual defaults.
          </p>
          <p className="model-info">
            Model: Merton (1974) • No AI/ML • Classical quantitative finance
          </p>
        </div>
      </footer>
    </div>
  );
}

export default App;

