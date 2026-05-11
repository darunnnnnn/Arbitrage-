"""
Data fetcher — routes to Zerodha (real data) or yfinance (fallback).

Set USE_ZERODHA = True once your API key + access token are in settings.py.
"""

import pandas as pd
from config.settings import ZERODHA_API_KEY

# Auto-detect: if credentials are filled in, use Zerodha
USE_ZERODHA = (
    ZERODHA_API_KEY != "<YOUR_API_KEY>"
)


def fetch_pair(symbol: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Returns (nse_df, bse_df) for the given symbol name e.g. "RELIANCE".
    Columns: open, high, low, close, volume. Index: datetime (tz-naive).
    """
    if USE_ZERODHA:
        from data.zerodha_fetcher import fetch_pair as _zerodha_fetch
        return _zerodha_fetch(symbol)
    else:
        return _yfinance_fetch(symbol)


def _yfinance_fetch(symbol: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    import yfinance as yf
    from config.settings import DATA_FROM, DATA_TO

    # yfinance interval closest to Zerodha's 5minute
    interval = "5m"
    period   = "60d"

    def _dl(ticker: str) -> pd.DataFrame:
        df = yf.download(ticker, period=period, interval=interval,
                         progress=False, auto_adjust=True)
        if df.empty:
            raise ValueError(f"No data for {ticker}")
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df.columns = [c.lower() for c in df.columns]
        df.index = pd.to_datetime(df.index).tz_localize(None)
        return df[["open", "high", "low", "close", "volume"]]

    return _dl(f"{symbol}.NS"), _dl(f"{symbol}.BO")
