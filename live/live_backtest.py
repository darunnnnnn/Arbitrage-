"""
Live Backtest
=============
Run: python main.py --live-backtest

Reads live/trade_log.csv and produces a full report.
"""

import os
import sys
import io
import pandas as pd

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

LOG_FILE = os.path.join(os.path.dirname(__file__), "trade_log.csv")


def run():
    if not os.path.exists(LOG_FILE):
        print("No trade log found. Run: python main.py --live")
        return

    trades = pd.read_csv(LOG_FILE, parse_dates=["time_ist"])

    if trades.empty:
        print("Trade log is empty. No trades recorded yet.")
        return

    print(f"\nLive Backtest Report")
    print(f"{'='*90}")
    print(f"Total trades : {len(trades)}")
    print(f"Period       : {trades['time_ist'].min()} to {trades['time_ist'].max()}")
    print()

    # Per symbol summary
    for sym, grp in trades.groupby("symbol"):
        wins = grp[grp["net_pnl_inr"] > 0]
        print(f"  {sym}")
        print(f"    Trades     : {len(grp)}")
        print(f"    Win rate   : {len(wins)/len(grp)*100:.1f}%")
        print(f"    Gross P&L  : Rs.{grp['gross_pnl_inr'].sum():,.2f}")
        print(f"    Total cost : Rs.{grp['total_cost_inr'].sum():,.2f}")
        print(f"    Net P&L    : Rs.{grp['net_pnl_inr'].sum():,.2f}")
        print()

    # Per trade breakdown
    print(f"  {'#':<4} {'Symbol':<12} {'Time IST':<22} {'Buy':<4} {'Sell':<4} {'Buy@':>8} {'Sell@':>8} {'Qty':>4} {'Spread%':>8} {'Cost':>8} {'Net P&L':>10}")
    print(f"  {'-'*100}")
    for i, t in trades.iterrows():
        print(
            f"  {i+1:<4} "
            f"{t['symbol']:<12} "
            f"{str(t['time_ist']):<22} "
            f"{t['buy_exchange']:<4} "
            f"{t['sell_exchange']:<4} "
            f"{t['buy_price']:>8.2f} "
            f"{t['sell_price']:>8.2f} "
            f"{t['qty']:>4} "
            f"{t['spread_pct']:>7.4f}% "
            f"Rs.{t['total_cost_inr']:>6.2f} "
            f"Rs.{t['net_pnl_inr']:>8,.2f}"
        )

    # Overall
    wins     = trades[trades["net_pnl_inr"] > 0]
    cum_pnl  = trades["net_pnl_inr"].cumsum()
    drawdown = (cum_pnl - cum_pnl.cummax()).min()

    print(f"\n{'='*90}")
    print(f"  OVERALL SUMMARY")
    print(f"  Total trades    : {len(trades)}")
    print(f"  Win rate        : {len(wins)/len(trades)*100:.1f}%")
    print(f"  Total gross P&L : Rs.{trades['gross_pnl_inr'].sum():,.2f}")
    print(f"  Total costs     : Rs.{trades['total_cost_inr'].sum():,.2f}")
    print(f"  Total net P&L   : Rs.{trades['net_pnl_inr'].sum():,.2f}")
    print(f"  Max drawdown    : Rs.{drawdown:,.2f}")
    print(f"  Best trade      : Rs.{trades['net_pnl_inr'].max():,.2f}")
    print(f"  Worst trade     : Rs.{trades['net_pnl_inr'].min():,.2f}")


if __name__ == "__main__":
    run()
