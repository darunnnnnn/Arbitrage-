"""
Backtester — 2-order delivery arbitrage model.

Trade:
  Order 1 -> Buy  qty shares on cheaper exchange (NSE or BSE)
  Order 2 -> Sell qty shares on dearer  exchange (BSE or NSE)

Zerodha delivery equity charges:
  - Brokerage  : 0 (free for delivery)
  - STT        : 0.1% on sell-side value only
  - Exchange   : NSE 0.00297% / BSE 0.00375% of turnover
  - SEBI       : 0.0001% of turnover
  - GST        : 18% on exchange txn charge only
  - Stamp duty : 0.015% on buy-side value only
  - Slippage   : 0.05% per leg

P&L = (sell_price - buy_price) * qty - total_charges
"""

import math
import pandas as pd
from config.settings import COSTS, CAPITAL_PER_TRADE


def _charges(buy_price: float, sell_price: float, qty: int,
             buy_exch: str, sell_exch: str) -> float:
    """Total charges for one intraday arb trade (2 orders)."""
    buy_value  = buy_price  * qty
    sell_value = sell_price * qty
    c = COSTS

    brokerage  = min(c["brokerage_per_order_inr"], buy_value  * 0.0003) + \
                  min(c["brokerage_per_order_inr"], sell_value * 0.0003)

    stt       = sell_value * c["stt_sell_pct"] / 100

    txn_buy    = buy_value  * (c["nse_txn_charge_pct"] if buy_exch  == "NSE" else c["bse_txn_charge_pct"]) / 100
    txn_sell   = sell_value * (c["nse_txn_charge_pct"] if sell_exch == "NSE" else c["bse_txn_charge_pct"]) / 100
    txn_total  = txn_buy + txn_sell

    sebi       = (buy_value + sell_value) * c["sebi_fee_pct"] / 100
    gst        = (brokerage + txn_total)  * c["gst_pct"] / 100
    stamp      = buy_value  * c["stamp_duty_pct"] / 100

    return brokerage + stt + txn_total + sebi + gst + stamp


def run_backtest(events: pd.DataFrame, spread_df: pd.DataFrame) -> pd.DataFrame:
    if events.empty:
        return pd.DataFrame()

    trades = []

    for _, ev in events.iterrows():
        try:
            entry_bar = spread_df.loc[ev["start"]]
        except KeyError:
            continue

        buy_exch  = ev["buy_exchange"]
        sell_exch = ev["sell_exchange"]

        buy_price  = entry_bar["close_nse"] if buy_exch  == "NSE" else entry_bar["close_bse"]
        sell_price = entry_bar["close_bse"] if sell_exch == "BSE" else entry_bar["close_nse"]

        qty = math.floor(CAPITAL_PER_TRADE / (buy_price + sell_price))
        if qty <= 0:
            continue

        total_charges = _charges(buy_price, sell_price, qty, buy_exch, sell_exch)
        gross_pnl     = (sell_price - buy_price) * qty
        net_pnl       = gross_pnl - total_charges

        trades.append({
            "entry_time":      ev["start"],
            "entry_date":      ev["start"].strftime("%Y-%m-%d"),
            "entry_time_only": ev["start"].strftime("%H:%M:%S"),
            "window_duration": f"{ev.get('duration_bars', 1) * 1} mins",
            "buy_exchange":    buy_exch,
            "sell_exchange":   sell_exch,
            "qty":             qty,
            "buy_price":       round(buy_price,      2),
            "sell_price":      round(sell_price,     2),
            "spread_pct":      round(ev["avg_spread_pct"], 4),
            "gross_pnl_inr":   round(gross_pnl,      2),
            "total_cost_inr":  round(total_charges,  2),
            "net_pnl_inr":     round(net_pnl,        2),
            "is_profitable":   net_pnl > 0,
        })

    return pd.DataFrame(trades)


def summarize_backtest(trades: pd.DataFrame) -> dict:
    if trades.empty:
        return {"total_trades": 0}

    wins     = trades[trades["is_profitable"]]
    cum_pnl  = trades["net_pnl_inr"].cumsum()
    drawdown = (cum_pnl - cum_pnl.cummax()).min()

    return {
        "total_trades":        len(trades),
        "win_rate_pct":        round(len(wins) / len(trades) * 100, 2),
        "total_gross_pnl_inr": round(trades["gross_pnl_inr"].sum(), 2),
        "total_cost_inr":      round(trades["total_cost_inr"].sum(), 2),
        "total_net_pnl_inr":   round(trades["net_pnl_inr"].sum(), 2),
        "avg_net_pnl_inr":     round(trades["net_pnl_inr"].mean(), 2),
        "best_trade_inr":      round(trades["net_pnl_inr"].max(), 2),
        "worst_trade_inr":     round(trades["net_pnl_inr"].min(), 2),
        "max_drawdown_inr":    round(drawdown, 2),
        "avg_qty":             round(trades["qty"].mean(), 1),
    }
