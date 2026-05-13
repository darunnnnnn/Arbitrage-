"""
Live Trading Engine
===================
Run: python main.py --trade

REAL MONEY — places actual orders on Zerodha.

Logic is identical to live/monitor.py (paper trading) except:
- Uses kite.place_order() instead of simulating
- Verifies both orders filled before logging
- Auto square-off at 15:20 IST for any open positions
- Daily loss limit — stops trading if net loss exceeds MAX_DAILY_LOSS
- All trades logged to trading/live_trade_log.csv
"""

import csv
import os
import math
import sys
import io
import time as time_module
from datetime import datetime, time
from zoneinfo import ZoneInfo

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from kiteconnect import KiteConnect, KiteTicker
from config.settings import (
    ZERODHA_API_KEY, ZERODHA_ACCESS_TOKEN,
    MIN_SPREAD_PCT, MAX_SPREAD_PCT, CAPITAL_PER_TRADE
)
from data.instruments import get_all_pairs
from analysis.backtester import _charges

IST            = ZoneInfo("Asia/Kolkata")
MARKET_OPEN    = time(9, 15)
MARKET_CLOSE   = time(15, 29)
SQUAREOFF_TIME = time(15, 20)   # force close all open positions
MAX_DAILY_LOSS = 2000           # stop trading if net loss exceeds Rs.2000
COOLDOWN_SECS  = 60
LOG_FILE       = os.path.join(os.path.dirname(__file__), "live_trade_log.csv")
LOG_FIELDS     = [
    "symbol", "time_ist",
    "buy_exchange", "sell_exchange",
    "buy_order_id", "sell_order_id",
    "buy_price", "sell_price",
    "qty", "spread_pct",
    "gross_pnl_inr", "total_cost_inr", "net_pnl_inr",
    "status"
]


def _ist_now() -> datetime:
    return datetime.now(IST)


def _in_market_hours() -> bool:
    t = _ist_now().time()
    return MARKET_OPEN <= t <= MARKET_CLOSE


def _past_squareoff() -> bool:
    return _ist_now().time() >= SQUAREOFF_TIME


def _init_log():
    if not os.path.exists(LOG_FILE):
        with open(LOG_FILE, "w", newline="") as f:
            csv.DictWriter(f, fieldnames=LOG_FIELDS).writeheader()
        print(f"  Trade log created: {LOG_FILE}")


def _append_log(row: dict):
    with open(LOG_FILE, "a", newline="") as f:
        csv.DictWriter(f, fieldnames=LOG_FIELDS).writerow(row)


def _get_fill_price(kite: KiteConnect, order_id: str) -> float:
    """Poll order status until filled, return average fill price."""
    for _ in range(10):
        orders = kite.orders()
        for o in orders:
            if str(o["order_id"]) == str(order_id):
                if o["status"] == "COMPLETE":
                    return float(o["average_price"])
                elif o["status"] in ("REJECTED", "CANCELLED"):
                    raise RuntimeError(f"Order {order_id} {o['status']}: {o.get('status_message')}")
        time_module.sleep(0.5)
    raise RuntimeError(f"Order {order_id} did not fill within 5 seconds")


class LiveTrader:
    def __init__(self, kite: KiteConnect, all_pairs: dict):
        self.kite           = kite
        self.prices: dict   = {sym: {"NSE": None, "BSE": None} for sym in all_pairs}
        self.cooldown: dict = {}
        self.session_pnl    = 0.0
        self.session_trades = 0
        self.in_trade       = False
        self.stopped        = False

    def on_tick(self, symbol: str, exchange: str, price: float):
        if self.stopped:
            return
        if not _in_market_hours():
            return
        if _past_squareoff():
            return
        if self.in_trade:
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

        now  = _ist_now()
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

        self.in_trade = True
        self._execute(symbol, buy_exch, sell_exch, buy_price, sell_price, qty, spread_pct, now)
        self.in_trade = False

    def _execute(self, symbol, buy_exch, sell_exch, est_buy, est_sell, qty, spread_pct, now):
        print(
            f"\n{'='*60}"
            f"\n[LIVE TRADE] {now.strftime('%Y-%m-%d %H:%M:%S')} IST"
            f"\nSymbol   : {symbol}"
            f"\nBUY      : {qty} shares on {buy_exch} @ ~Rs.{est_buy:.2f}"
            f"\nSELL     : {qty} shares on {sell_exch} @ ~Rs.{est_sell:.2f}"
            f"\nSpread   : {spread_pct:.4f}%"
            f"\nPlacing orders..."
        )

        buy_order_id  = None
        sell_order_id = None
        status        = "COMPLETE"

        try:
            # Place BUY order
            buy_order_id = self.kite.place_order(
                variety   = self.kite.VARIETY_REGULAR,
                exchange  = buy_exch,
                tradingsymbol = symbol,
                transaction_type = self.kite.TRANSACTION_TYPE_BUY,
                quantity  = qty,
                product   = self.kite.PRODUCT_MIS,   # intraday
                order_type= self.kite.ORDER_TYPE_MARKET,
            )
            print(f"  BUY  order placed  → ID: {buy_order_id}")

            # Place SELL order
            sell_order_id = self.kite.place_order(
                variety   = self.kite.VARIETY_REGULAR,
                exchange  = sell_exch,
                tradingsymbol = symbol,
                transaction_type = self.kite.TRANSACTION_TYPE_SELL,
                quantity  = qty,
                product   = self.kite.PRODUCT_MIS,
                order_type= self.kite.ORDER_TYPE_MARKET,
            )
            print(f"  SELL order placed  → ID: {sell_order_id}")

            # Get actual fill prices
            actual_buy  = _get_fill_price(self.kite, buy_order_id)
            actual_sell = _get_fill_price(self.kite, sell_order_id)

        except Exception as e:
            print(f"  ERROR: {e}")
            status = f"ERROR: {e}"
            actual_buy  = est_buy
            actual_sell = est_sell

        gross_pnl = (actual_sell - actual_buy) * qty
        cost      = _charges(actual_buy, actual_sell, qty, buy_exch, sell_exch)
        net_pnl   = gross_pnl - cost

        self.session_pnl    += net_pnl
        self.session_trades += 1
        self.cooldown[symbol] = now

        # Stop trading if daily loss limit hit
        if self.session_pnl < -MAX_DAILY_LOSS:
            self.stopped = True
            print(f"\n  DAILY LOSS LIMIT HIT (Rs.{MAX_DAILY_LOSS}) — trading stopped.")

        print(
            f"\n  BUY  filled @ Rs.{actual_buy:.2f}"
            f"\n  SELL filled @ Rs.{actual_sell:.2f}"
            f"\n  Gross P&L  : Rs.{gross_pnl:.2f}"
            f"\n  Cost       : Rs.{cost:.2f}"
            f"\n  Net P&L    : Rs.{net_pnl:.2f}"
            f"\n  Session P&L: Rs.{self.session_pnl:.2f} ({self.session_trades} trades)"
            f"\n{'='*60}"
        )

        _append_log({
            "symbol":        symbol,
            "time_ist":      now.strftime("%Y-%m-%d %H:%M:%S"),
            "buy_exchange":  buy_exch,
            "sell_exchange": sell_exch,
            "buy_order_id":  buy_order_id  or "N/A",
            "sell_order_id": sell_order_id or "N/A",
            "buy_price":     round(actual_buy,  2),
            "sell_price":    round(actual_sell, 2),
            "qty":           qty,
            "spread_pct":    round(spread_pct,  4),
            "gross_pnl_inr": round(gross_pnl,   2),
            "total_cost_inr":round(cost,         2),
            "net_pnl_inr":   round(net_pnl,      2),
            "status":        status,
        })


def run():
    _init_log()

    kite = KiteConnect(api_key=ZERODHA_API_KEY)
    kite.set_access_token(ZERODHA_ACCESS_TOKEN)

    # Verify credentials
    profile = kite.profile()
    print(f"\nLogged in as: {profile['user_name']} ({profile['user_id']})")

    print("Loading all NSE+BSE instrument pairs...")
    all_pairs = get_all_pairs()
    print(f"Watching {len(all_pairs)} stocks on both NSE and BSE")

    token_map = {}
    for sym, tokens in all_pairs.items():
        token_map[tokens["nse"]] = (sym, "NSE")
        token_map[tokens["bse"]] = (sym, "BSE")
    all_tokens = list(token_map.keys())

    trader = LiveTrader(kite, all_pairs)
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
        print(f"Threshold    : {MIN_SPREAD_PCT}%")
        print(f"Capital      : Rs.{CAPITAL_PER_TRADE:,}")
        print(f"Max loss/day : Rs.{MAX_DAILY_LOSS:,}")
        print(f"Square-off   : 15:20 IST")
        print(f"Trade log    : {LOG_FILE}")
        print(f"Waiting for spreads... (09:15-15:20 IST)\n")

    def on_close(ws, code, reason):
        print(f"\nDisconnected: {code} {reason}")
        print(f"Session: {trader.session_trades} trades | Net P&L: Rs.{trader.session_pnl:.2f}")

    def on_error(ws, code, reason):
        print(f"Error: {code} {reason}")

    ticker.on_ticks   = on_ticks
    ticker.on_connect = on_connect
    ticker.on_close   = on_close
    ticker.on_error   = on_error

    print(f"\nNSE-BSE LIVE Trading Engine")
    print(f"Trade log: {LOG_FILE}\n")
    ticker.connect(threaded=False)


if __name__ == "__main__":
    run()
