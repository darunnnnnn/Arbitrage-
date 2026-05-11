"""
Central configuration for the NSE-BSE arbitrage system.
"""
from datetime import datetime, timedelta

# ── Zerodha credentials ───────────────────────────────────────────────────────
# Generate access token daily via Zerodha login flow (see data/zerodha_auth.py)
ZERODHA_API_KEY      = "<YOUR_API_KEY>"
ZERODHA_CLIENT_ID    = "<YOUR_CLIENT_ID>"
ZERODHA_ACCESS_TOKEN = "<YOUR_ACCESS_TOKEN>"   # run data/zerodha_auth.py each morning to refresh

# ── Instrument token map ──────────────────────────────────────────────────────
# Token lookup: https://api.kite.trade/instruments  (download CSV, search by tradingsymbol)
# Format: "SYMBOL": {"nse": <NSE_token>, "bse": <BSE_token>}
INSTRUMENTS = {
    "RELIANCE":  {"nse": 738561,   "bse": 128083204},
    "TCS":       {"nse": 2953217,  "bse": 136330244},
    "INFY":      {"nse": 408065,   "bse": 128053508},
}

# ── Data settings ─────────────────────────────────────────────────────────────
# Zerodha historical API limits: 60 days for minute data, 400 days for day data
DATA_FROM = datetime.today() - timedelta(days=60)
DATA_TO   = datetime.today()
DATA_INTERVAL = "5minute"   # Zerodha intervals: minute, 3minute, 5minute, 10minute,
                             # 15minute, 30minute, 60minute, day

# ── Spread detection ──────────────────────────────────────────────────────────
MIN_SPREAD_PCT    = 0.05   # minimum spread % to flag as opportunity
MAX_SPREAD_PCT    = 2.0    # above this is likely a data/corporate-action error
MIN_DURATION_BARS = 1      # spread must persist for at least N consecutive bars

# ── Transaction cost model ────────────────────────────────────────────────────
# All values are EXACT rates as per SEBI/exchange schedule (2024)
COSTS = {
    # Zerodha intraday equity
    # Brokerage: flat Rs.20 per order, 2 orders per trade (buy + sell)
    "brokerage_per_order_inr": 20.0,

    # STT: 0.025% on both buy AND sell side for intraday
    "stt_buy_pct":             0.025,
    "stt_sell_pct":            0.025,

    # Exchange transaction charges
    "nse_txn_charge_pct":      0.00297,
    "bse_txn_charge_pct":      0.00375,

    # SEBI turnover fee
    "sebi_fee_pct":            0.0001,

    # GST @ 18% on brokerage + exchange txn charge
    "gst_pct":                 18.0,

    # Stamp duty: 0.003% on buy side only (intraday rate)
    "stamp_duty_pct":          0.003,

    # Slippage: removed — not a real Zerodha charge
    # "slippage_pct": 0.05,
}

# ── Backtest settings ─────────────────────────────────────────────────────────
CAPITAL_PER_TRADE    = 100_000   # Rs. allocated to each arb trade (both legs combined)
EXIT_ON_SPREAD_CLOSE = True      # exit when spread drops below MIN_SPREAD_PCT
MAX_HOLD_BARS        = 6         # force-exit after N bars regardless

# ── Reporting ─────────────────────────────────────────────────────────────────
REPORT_OUTPUT_DIR = "reports"
