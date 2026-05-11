# NSE-BSE Arbitrage Research & Backtest System

Researches and backtests NSE vs BSE arbitrage opportunities for the same stock using real Zerodha KiteConnect data.

## Setup

### 1. Install dependencies
```
pip install -r requirements.txt
```

### 2. Add your Zerodha credentials
Open `config/settings.py` and fill in:
```python
ZERODHA_API_KEY      = "your_api_key"
ZERODHA_CLIENT_ID    = "your_client_id"
ZERODHA_ACCESS_TOKEN = "your_access_token"
```

Open `data/zerodha_auth.py` and fill in:
```python
api_secret = "your_api_secret"
```

### 3. Generate access token (run every morning)
```
python -m data.zerodha_auth
```
Paste the printed token into `config/settings.py → ZERODHA_ACCESS_TOKEN`

### 4. Run the backtest
```
python main.py
```

## Project Structure

```
config/settings.py          # all config: credentials, symbols, costs, thresholds
data/fetcher.py             # routes to Zerodha or yfinance fallback
data/zerodha_fetcher.py     # real KiteConnect historical data fetch
data/zerodha_auth.py        # daily login flow to generate access token
data/processor.py           # aligns NSE/BSE data, computes spread
analysis/spread_detector.py # detects spread events
analysis/backtester.py      # simulates trades with real Zerodha charges
reporting/visualizer.py     # generates charts
main.py                     # orchestrator
```

## Cost Model (Intraday Equity)
- Brokerage: Rs.20 per order × 2 orders
- STT: 0.025% on buy + sell
- Exchange charge: NSE 0.00297% / BSE 0.00375%
- GST: 18% on brokerage + exchange charge
- SEBI: 0.0001%
- Stamp duty: 0.003% on buy side
