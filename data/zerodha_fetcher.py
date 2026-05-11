"""
Zerodha KiteConnect data fetcher.

Uses instrument tokens (not trading symbols) for historical data.
Token map lives in config/settings.py → INSTRUMENTS.

Zerodha historical_data() returns list of dicts:
  [{"date": datetime, "open": float, "high": float,
    "low": float, "close": float, "volume": int}, ...]
"""

import pandas as pd
from datetime import datetime, timedelta
from kiteconnect import KiteConnect
from config.settings import (
    ZERODHA_API_KEY, ZERODHA_ACCESS_TOKEN,
    DATA_INTERVAL, INSTRUMENTS
)

def get_kite() -> KiteConnect:
    kite = KiteConnect(api_key=ZERODHA_API_KEY)
    kite.set_access_token(ZERODHA_ACCESS_TOKEN)
    return kite


def _fetch_ohlcv(instrument_token: int, exchange_label: str) -> pd.DataFrame:
    kite = get_kite()
    from_date = datetime.today() - timedelta(days=60)
    to_date   = datetime.today()
    records = kite.historical_data(
        instrument_token=instrument_token,
        from_date=from_date,
        to_date=to_date,
        interval=DATA_INTERVAL,
        continuous=False,
        oi=False,
    )
    if not records:
        raise ValueError(f"No data returned for token {instrument_token} ({exchange_label})")

    df = pd.DataFrame(records)
    df.rename(columns={"date": "datetime"}, inplace=True)
    df.set_index("datetime", inplace=True)
    df.index = pd.to_datetime(df.index).tz_convert(None)
    df.columns = [c.lower() for c in df.columns]
    return df[["open", "high", "low", "close", "volume"]]


def fetch_pair(symbol: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Fetches NSE and BSE OHLCV for a given symbol name (e.g. "RELIANCE").
    Returns (nse_df, bse_df).
    """
    tokens = INSTRUMENTS.get(symbol)
    if tokens is None:
        raise ValueError(f"Symbol '{symbol}' not found in INSTRUMENTS map in settings.py")

    nse_df = _fetch_ohlcv(tokens["nse"], f"{symbol}:NSE")
    bse_df = _fetch_ohlcv(tokens["bse"], f"{symbol}:BSE")
    return nse_df, bse_df
