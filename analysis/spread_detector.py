"""
Detects spread opportunity events from the aligned price DataFrame.

An "event" is a contiguous block of bars where spread_pct >= MIN_SPREAD_PCT
and spread_pct <= MAX_SPREAD_PCT, lasting at least MIN_DURATION_BARS.
"""

import pandas as pd
from config.settings import MIN_SPREAD_PCT, MAX_SPREAD_PCT, MIN_DURATION_BARS


def detect_events(spread_df: pd.DataFrame) -> pd.DataFrame:
    """
    Returns a DataFrame of spread events with columns:
      start, end, duration_bars, peak_spread_pct, avg_spread_pct,
      entry_price_buy, entry_price_sell, buy_exchange, sell_exchange
    """
    df = spread_df.copy()
    df["opportunity"] = (
        (df["spread_pct"] >= MIN_SPREAD_PCT) &
        (df["spread_pct"] <= MAX_SPREAD_PCT)
    )

    events = []
    in_event = False
    event_start = None
    event_rows = []

    for ts, row in df.iterrows():
        if row["opportunity"]:
            if not in_event:
                in_event = True
                event_start = ts
                event_rows = []
            event_rows.append(row)
        else:
            if in_event:
                in_event = False
                if len(event_rows) >= MIN_DURATION_BARS:
                    edf = pd.DataFrame(event_rows)
                    first = event_rows[0]
                    events.append({
                        "start":            event_start,
                        "end":              ts,
                        "duration_bars":    len(event_rows),
                        "peak_spread_pct":  edf["spread_pct"].max(),
                        "avg_spread_pct":   edf["spread_pct"].mean(),
                        "entry_price_buy":  first["close_nse"] if first["buy_exchange"] == "NSE" else first["close_bse"],
                        "entry_price_sell": first["close_bse"] if first["buy_exchange"] == "NSE" else first["close_nse"],
                        "buy_exchange":     first["buy_exchange"],
                        "sell_exchange":    first["sell_exchange"],
                    })

    return pd.DataFrame(events)


def summarize_detection(events: pd.DataFrame, spread_df: pd.DataFrame) -> dict:
    """High-level detection statistics."""
    total_bars = len(spread_df)
    if events.empty:
        return {"total_events": 0, "opportunity_rate_pct": 0.0}

    bars_in_events = events["duration_bars"].sum()
    return {
        "total_events":          len(events),
        "opportunity_rate_pct":  round(bars_in_events / total_bars * 100, 2),
        "avg_duration_bars":     round(events["duration_bars"].mean(), 2),
        "max_duration_bars":     events["duration_bars"].max(),
        "avg_peak_spread_pct":   round(events["peak_spread_pct"].mean(), 4),
        "max_peak_spread_pct":   round(events["peak_spread_pct"].max(), 4),
    }
