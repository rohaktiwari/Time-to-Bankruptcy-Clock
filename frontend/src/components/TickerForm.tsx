import { useState, FormEvent } from 'react';
import './TickerForm.css';

interface TickerFormProps {
  onSubmit: (ticker: string, horizonYears: number) => void;
  isLoading: boolean;
}

const HORIZON_OPTIONS = [
  { value: 1, label: '1 Year' },
  { value: 3, label: '3 Years' },
  { value: 5, label: '5 Years' },
];

export default function TickerForm({ onSubmit, isLoading }: TickerFormProps) {
  const [ticker, setTicker] = useState('');
  const [horizon, setHorizon] = useState(1);

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (ticker.trim() && !isLoading) {
      onSubmit(ticker.trim().toUpperCase(), horizon);
    }
  };

  return (
    <form className="ticker-form" onSubmit={handleSubmit}>
      <div className="form-group ticker-group">
        <label htmlFor="ticker" className="form-label">
          Stock Ticker
        </label>
        <div className="input-wrapper">
          <span className="input-prefix">$</span>
          <input
            id="ticker"
            type="text"
            value={ticker}
            onChange={(e) => setTicker(e.target.value.toUpperCase())}
            placeholder="AAPL"
            className="ticker-input"
            maxLength={10}
            disabled={isLoading}
            autoComplete="off"
            spellCheck="false"
          />
        </div>
      </div>

      <div className="form-group horizon-group">
        <label className="form-label">Time Horizon</label>
        <div className="horizon-buttons">
          {HORIZON_OPTIONS.map((opt) => (
            <button
              key={opt.value}
              type="button"
              className={`horizon-btn ${horizon === opt.value ? 'active' : ''}`}
              onClick={() => setHorizon(opt.value)}
              disabled={isLoading}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      <button
        type="submit"
        className="submit-btn"
        disabled={!ticker.trim() || isLoading}
      >
        {isLoading ? (
          <>
            <span className="btn-spinner" />
            Analyzing...
          </>
        ) : (
          <>
            <span className="btn-icon">⚡</span>
            Analyze Risk
          </>
        )}
      </button>
    </form>
  );
}

