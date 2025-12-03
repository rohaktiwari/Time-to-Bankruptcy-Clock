# Time-to-Bankruptcy Clock

A web application that estimates default risk for public companies using the **Merton structural credit model**. No AI or machine learning — just classical quantitative finance and numerical methods.

## What It Does

Given a stock ticker (e.g., AAPL, TSLA), this tool computes:

1. **Distance to Default (DD)** — measured in standard deviations (σ units)
2. **Probability of Default (PD)** — over a user-selected time horizon (1, 3, or 5 years)
3. **Stress Scenarios** — how PD changes under adverse conditions (higher volatility, increased debt, rising rates)

## The Merton Model (Brief Overview)

The Merton model (1974) treats a company's **equity as a call option** on its assets. The key insight: shareholders have the right (but not obligation) to "buy" the company's assets by paying off its debt at maturity. If asset value falls below debt, shareholders walk away — that's default.

**Core equations:**

- Equity value: `E = V·N(d₁) - D·e^(-rT)·N(d₂)`
- Where:
  - `V` = firm asset value
  - `D` = debt face value
  - `r` = risk-free rate
  - `T` = time horizon
  - `σ_A` = asset volatility
  - `N(·)` = standard normal CDF

Since we observe equity (stock price × shares) but not assets directly, we **solve numerically** for `V` and `σ_A` using:
1. The option pricing equation above
2. The relationship: `σ_E = N(d₁) · (V/E) · σ_A`

Once solved, **Distance to Default** is:

```
DD = [ln(V/D) + (r - 0.5·σ_A²)·T] / (σ_A·√T)
```

And **Default Probability** is simply: `PD = N(-DD)`

## Project Structure

```
/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI application
│   │   ├── core/config.py       # Configuration
│   │   ├── models/merton.py     # Merton model math
│   │   ├── services/data_fetcher.py  # Market data
│   │   └── schemas.py           # Pydantic models
│   ├── tests/test_merton.py     # Unit tests
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── main.tsx
│   │   ├── App.tsx
│   │   └── components/
│   │       ├── TickerForm.tsx
│   │       ├── ResultsPanel.tsx
│   │       ├── ClockGauge.tsx
│   │       └── PDSensitivityChart.tsx
│   ├── package.json
│   └── vite.config.ts
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.10+
- Node.js 18+
- npm or yarn

### Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv

# Activate (Windows)
venv\Scripts\activate
# Activate (macOS/Linux)
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run the server
uvicorn app.main:app --reload --port 8000
```

The API will be available at `http://localhost:8000`

- API docs: `http://localhost:8000/docs`
- Health check: `http://localhost:8000/api/health`

### Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Run development server
npm run dev
```

The app will be available at `http://localhost:5173`

## API Endpoints

### `GET /api/ttb`

Compute default risk for a ticker.

**Query Parameters:**
- `ticker` (required): Stock symbol (e.g., "AAPL")
- `horizon_years` (optional): Time horizon in years (default: 1.0)

**Example Response:**
```json
{
  "ticker": "AAPL",
  "horizon_years": 1.0,
  "distance_to_default": 4.25,
  "default_probability": 0.00001,
  "inputs": {
    "equity_value": 2500000000000,
    "equity_volatility": 0.28,
    "debt_face_value": 120000000000,
    "risk_free_rate": 0.045,
    "asset_value": 2620000000000,
    "asset_volatility": 0.25
  },
  "stress_scenarios": [...]
}
```

### `GET /api/health`

Returns `{"status": "healthy"}`

## Data Sources

Currently uses **yfinance** for:
- Stock prices and shares outstanding
- Balance sheet data (debt figures)
- Historical prices for volatility calculation

The data fetcher is designed as a pluggable module — easy to swap in Bloomberg, Refinitiv, or other providers.

## Limitations

- The Merton model assumes debt is a single zero-coupon bond maturing at time T
- Real companies have complex capital structures
- Uses historical volatility as a proxy for expected future volatility
- Market data quality depends on the data provider

## License

MIT

