"""
Paper Trading Monitor
=====================
Run: python main.py --live

- Watches ALL stocks on both NSE and BSE (2268 pairs)
- Instant trade: BUY cheaper exchange + SELL dearer exchange simultaneously
- No exit logic — profit is locked at entry
- 60 second cooldown per symbol to avoid duplicate trades
- All trades saved to live/trade_log.csv
"""

import csv
import os
import math
import sys
import io
from datetime import datetime, time
from zoneinfo import ZoneInfo

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from kiteconnect import KiteTicker
from config.settings import (
    ZERODHA_API_KEY, ZERODHA_ACCESS_TOKEN,
    MIN_SPREAD_PCT, MAX_SPREAD_PCT, CAPITAL_PER_TRADE
)
from data.instruments import get_all_pairs
from analysis.backtester import _charges

IST          = ZoneInfo("Asia/Kolkata")
MARKET_OPEN  = time(9, 15)
MARKET_CLOSE = time(15, 29)
LOG_FILE     = os.path.join(os.path.dirname(__file__), "trade_log.csv")
LOG_FIELDS   = [
    "symbol", "time_ist",
    "buy_exchange", "sell_exchange",
    "buy_price", "sell_price",
    "qty", "spread_pct",
    "gross_pnl_inr", "total_cost_inr", "net_pnl_inr"
]
COOLDOWN_SECS = 60


def _ist_now() -> datetime:
    return datetime.now(IST)


def _in_market_hours() -> bool:
    t = _ist_now().time()
    return MARKET_OPEN <= t <= MARKET_CLOSE


def _init_log():
    if not os.path.exists(LOG_FILE):
        with open(LOG_FILE, "w", newline="") as f:
            csv.DictWriter(f, fieldnames=LOG_FIELDS).writeheader()
        print(f"  Trade log created: {LOG_FILE}")


def _append_log(row: dict):
    with open(LOG_FILE, "a", newline="") as f:
        csv.DictWriter(f, fieldnames=LOG_FIELDS).writerow(row)


class PaperTrader:
    def __init__(self, all_pairs: dict):
        self.prices: dict   = {sym: {"NSE": None, "BSE": None} for sym in all_pairs}
        self.cooldown: dict = {}
        self.session_pnl    = 0.0
        self.session_trades = 0
        self.in_trade       = False  # one trade at a time

    def on_tick(self, symbol: str, exchange: str, price: float):
        if not _in_market_hours():
            return

        if symbol not in self.prices:
            self.prices[symbol] = {"NSE": None, "BSE": None}

        self.prices[symbol][exchange] = price
        nse = self.prices[symbol]["NSE"]
        bse = self.prices[symbol]["BSE"]

        if nse is None or bse is None:
            return

        spread_pct = abs(nse - bse) / min(nse, bse) * 100

        if spread_pct < MIN_SPREAD_PCT or spread_pct > MAX_SPREAD_PCT:
            return

        now = _ist_now()

        # One trade at a time
        if self.in_trade:
            return

        # Cooldown check
        last = self.cooldown.get(symbol)
        if last and (now - last).total_seconds() < COOLDOWN_SECS:
            return

        buy_exch   = "NSE" if nse < bse else "BSE"
        sell_exch  = "BSE" if buy_exch == "NSE" else "NSE"
        buy_price  = nse   if buy_exch == "NSE" else bse
        sell_price = bse   if sell_exch == "BSE" else nse

        qty = math.floor(CAPITAL_PER_TRADE / (buy_price + sell_price))
        if qty <= 0:
            return

        gross_pnl = (sell_price - buy_price) * qty
        cost      = _charges(buy_price, sell_price, qty, buy_exch, sell_exch)
        net_pnl   = gross_pnl - cost

        self.in_trade        = True
        self.session_pnl    += net_pnl
        self.session_trades += 1
        self.cooldown[symbol] = now
        self.in_trade        = False

        print(
            f"\n{'='*60}"
            f"\n[PAPER TRADE] {now.strftime('%Y-%m-%d %H:%M:%S')} IST"
            f"\nSymbol      : {symbol}"
            f"\nBUY         : {qty} shares on {buy_exch} @ Rs.{buy_price:.2f}"
            f"\nSELL        : {qty} shares on {sell_exch} @ Rs.{sell_price:.2f}"
            f"\nSpread      : {spread_pct:.4f}%"
            f"\nGross P&L   : Rs.{gross_pnl:.2f}"
            f"\nCost        : Rs.{cost:.2f}"
            f"\nNet P&L     : Rs.{net_pnl:.2f}"
            f"\nSession P&L : Rs.{self.session_pnl:.2f} ({self.session_trades} trades)"
            f"\n{'='*60}"
        )

        _append_log({
            "symbol":        symbol,
            "time_ist":      now.strftime("%Y-%m-%d %H:%M:%S"),
            "buy_exchange":  buy_exch,
            "sell_exchange": sell_exch,
            "buy_price":     round(buy_price,  2),
            "sell_price":    round(sell_price, 2),
            "qty":           qty,
            "spread_pct":    round(spread_pct, 4),
            "gross_pnl_inr": round(gross_pnl,  2),
            "total_cost_inr":round(cost,        2),
            "net_pnl_inr":   round(net_pnl,     2),
        })


def run():
    _init_log()

    print("Loading all NSE+BSE instrument pairs...")
    all_pairs = get_all_pairs()
    print(f"Watching {len(all_pairs)} stocks on both NSE and BSE")

    token_map = {}
    for sym, tokens in all_pairs.items():
        token_map[tokens["nse"]] = (sym, "NSE")
        token_map[tokens["bse"]] = (sym, "BSE")
    all_tokens = list(token_map.keys())

    trader = PaperTrader(all_pairs)
    ticker = KiteTicker(ZERODHA_API_KEY, ZERODHA_ACCESS_TOKEN)

    def on_ticks(ws, ticks):
        for tick in ticks:
            token = tick["instrument_token"]
            if token not in token_map:
                continue
            symbol, exchange = token_map[token]
            price = tick.get("last_price", 0)
            if price > 0:
                trader.on_tick(symbol, exchange, price)

    def on_connect(ws, response):
        print("Connected to Zerodha WebSocket.")
        for i in range(0, len(all_tokens), 3000):
            batch = all_tokens[i:i + 3000]
            ws.subscribe(batch)
            ws.set_mode(ws.MODE_LTP, batch)
        print(f"Subscribed to {len(all_tokens)} tokens.")
        print(f"Threshold   : {MIN_SPREAD_PCT}%")
        print(f"Capital     : Rs.{CAPITAL_PER_TRADE:,}")
        print(f"Cooldown    : {COOLDOWN_SECS}s per symbol")
        print(f"Trade log   : {LOG_FILE}")
        print(f"Waiting for spreads... (09:15-15:29 IST)\n")

    def on_close(ws, code, reason):
        print(f"\nDisconnected: {code} {reason}")
        print(f"Session: {trader.session_trades} trades | Net P&L: Rs.{trader.session_pnl:.2f}")

    def on_error(ws, code, reason):
        print(f"Error: {code} {reason}")

    ticker.on_ticks   = on_ticks
    ticker.on_connect = on_connect
    ticker.on_close   = on_close
    ticker.on_error   = on_error

    print(f"\nNSE-BSE Paper Trading Monitor")
    print(f"Trade log: {LOG_FILE}\n")
    ticker.connect(threaded=False)


if __name__ == "__main__":
    run()
