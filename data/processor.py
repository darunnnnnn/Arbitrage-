"""
Aligns NSE and BSE price series and computes spread metrics.
"""

import pandas as pd


def align_and_compute_spread(nse: pd.DataFrame, bse: pd.DataFrame) -> pd.DataFrame:
    """
    Inner-joins NSE and BSE on timestamp, computes:
      - spread_abs  : NSE close - BSE close
      - spread_pct  : spread as % of the lower price
      - mid_price   : average of the two closes
    """
    # Flatten MultiIndex columns if yfinance returns them
    if isinstance(nse.columns, pd.MultiIndex):
        nse.columns = nse.columns.get_level_values(0)
    if isinstance(bse.columns, pd.MultiIndex):
        bse.columns = bse.columns.get_level_values(0)

    # Normalize timezone — strip tz so both align cleanly
    nse.index = pd.to_datetime(nse.index).tz_localize(None)
    bse.index = pd.to_datetime(bse.index).tz_localize(None)

    merged = nse[["close", "volume"]].join(
        bse[["close", "volume"]], how="inner", lsuffix="_nse", rsuffix="_bse"
    )
    merged.dropna(inplace=True)

    merged["spread_abs"] = merged["close_nse"] - merged["close_bse"]
    merged["spread_pct"] = (
        merged["spread_abs"].abs() / merged[["close_nse", "close_bse"]].min(axis=1) * 100
    )
    merged["mid_price"] = (merged["close_nse"] + merged["close_bse"]) / 2
    merged["buy_exchange"]  = merged.apply(
        lambda r: "NSE" if r["close_nse"] < r["close_bse"] else "BSE", axis=1
    )
    merged["sell_exchange"] = merged.apply(
        lambda r: "BSE" if r["close_nse"] < r["close_bse"] else "NSE", axis=1
    )
    return merged
