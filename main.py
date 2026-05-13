"""
NSE-BSE Arbitrage Research & Backtest System
Run: python main.py                  -> historical backtest
     python main.py --live           -> live spread monitor
     python main.py --live-backtest  -> report from live trade log
"""

import json
import sys
import io
import numpy as np

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from config.settings import INSTRUMENTS
from data.fetcher import fetch_pair, USE_ZERODHA
from data.processor import align_and_compute_spread
from analysis.spread_detector import detect_events, summarize_detection
from analysis.backtester import run_backtest, summarize_backtest
from reporting.visualizer import generate_all


class _NumpyEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, np.integer): return int(obj)
        if isinstance(obj, np.floating): return float(obj)
        return super().default(obj)


def run_symbol(symbol: str):
    print(f"\n{'='*55}")
    print(f"  {symbol}")
    print(f"{'='*55}")

    print("  [1/4] Fetching data...")
    nse_df, bse_df = fetch_pair(symbol)
    print(f"        NSE: {len(nse_df)} bars | BSE: {len(bse_df)} bars")

    print("  [2/4] Computing spread...")
    spread_df = align_and_compute_spread(nse_df, bse_df)
    print(f"        {len(spread_df)} aligned bars")

    print("  [3/4] Detecting spread events...")
    events = detect_events(spread_df)
    det_summary = summarize_detection(events, spread_df)
    print(f"        {json.dumps(det_summary, indent=8, cls=_NumpyEncoder)}")

    print("  [4/4] Backtesting...")
    trades = run_backtest(events, spread_df)
    bt_summary = summarize_backtest(trades)
    print(f"        {json.dumps(bt_summary, indent=8, cls=_NumpyEncoder)}")

    if not trades.empty:
        print("\n        Per-trade breakdown:")
        print(f"        {'#':<4} {'Date':<12} {'Time':<10} {'Window':<8} {'Buy':<4} {'Sell':<4} {'Buy@':>8} {'Sell@':>8} {'Qty':>4} {'Spread%':>8} {'Cost':>8} {'Net P&L':>10}")
        print(f"        {'-'*100}")
        for i, t in trades.iterrows():
            print(
                f"        {i+1:<4} "
                f"{t['entry_date']:<12} "
                f"{t['entry_time_only']:<10} "
                f"{t['window_duration']:<8} "
                f"{t['buy_exchange']:<4} "
                f"{t['sell_exchange']:<4} "
                f"{t['buy_price']:>8.2f} "
                f"{t['sell_price']:>8.2f} "
                f"{t['qty']:>4} "
                f"{t['spread_pct']:>7.4f}% "
                f"Rs.{t['total_cost_inr']:>6.2f} "
                f"Rs.{t['net_pnl_inr']:>8,.2f}"
            )

    print("  Generating charts...")
    generate_all(spread_df, events, trades, symbol)

    return {"symbol": symbol, "detection": det_summary, "backtest": bt_summary}


def main():
    source = "Zerodha KiteConnect" if USE_ZERODHA else "yfinance (fallback)"
    print(f"\nNSE-BSE Arbitrage System | Data source: {source}")

    results = []
    for symbol in INSTRUMENTS:
        try:
            result = run_symbol(symbol)
            results.append(result)
        except Exception as e:
            print(f"  ERROR [{symbol}]: {e}")

    print(f"\n{'='*70}")
    print(f"  {'SYMBOL':<12} {'EVENTS':>7} {'TRADES':>7} {'WIN%':>7} {'GROSS P&L':>12} {'COSTS':>10} {'NET P&L':>12}")
    print(f"  {'-'*68}")
    for r in results:
        bt  = r["backtest"]
        det = r["detection"]
        print(
            f"  {r['symbol']:<12} "
            f"{det.get('total_events', 0):>7} "
            f"{bt.get('total_trades', 0):>7} "
            f"{bt.get('win_rate_pct', 0):>6.1f}% "
            f"Rs.{bt.get('total_gross_pnl_inr', 0):>10,.2f} "
            f"Rs.{bt.get('total_cost_inr', 0):>8,.2f} "
            f"Rs.{bt.get('total_net_pnl_inr', 0):>10,.2f}"
        )


if __name__ == "__main__":
    if "--live" in sys.argv:
        from live.monitor import run
        run()
    elif "--live-backtest" in sys.argv:
        from live.live_backtest import run
        run()
    elif "--trade" in sys.argv:
        from trading.trader import run
        run()
    else:
        main()
