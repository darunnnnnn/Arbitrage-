"""
Generates charts and saves them to the reports directory.
"""

import os
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from config.settings import MIN_SPREAD_PCT, REPORT_OUTPUT_DIR


def _ensure_dir(symbol: str) -> str:
    path = os.path.join(REPORT_OUTPUT_DIR, symbol.replace(".", "_"))
    os.makedirs(path, exist_ok=True)
    return path


def plot_spread_over_time(spread_df: pd.DataFrame, events: pd.DataFrame, symbol: str):
    out = _ensure_dir(symbol)
    fig, axes = plt.subplots(2, 1, figsize=(14, 8), sharex=True)

    # Price comparison
    ax1 = axes[0]
    ax1.plot(spread_df.index, spread_df["close_nse"], label="NSE", linewidth=0.8)
    ax1.plot(spread_df.index, spread_df["close_bse"], label="BSE", linewidth=0.8, alpha=0.8)
    ax1.set_ylabel("Price (₹)")
    ax1.set_title(f"{symbol} — NSE vs BSE Price")
    ax1.legend()

    # Spread %
    ax2 = axes[1]
    ax2.plot(spread_df.index, spread_df["spread_pct"], color="purple", linewidth=0.7, label="Spread %")
    ax2.axhline(MIN_SPREAD_PCT, color="red", linestyle="--", linewidth=0.8, label=f"Threshold {MIN_SPREAD_PCT}%")

    if not events.empty:
        for _, ev in events.iterrows():
            ax2.axvspan(ev["start"], ev["end"], alpha=0.2, color="orange")

    ax2.set_ylabel("Spread (%)")
    ax2.set_xlabel("Time")
    ax2.legend()
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    fig.autofmt_xdate()

    plt.tight_layout()
    plt.savefig(os.path.join(out, "spread_over_time.png"), dpi=150)
    plt.close()


def plot_pnl_curve(trades: pd.DataFrame, symbol: str):
    if trades.empty:
        return
    out = _ensure_dir(symbol)
    trades = trades.sort_values("entry_time").copy()
    trades["cumulative_pnl"] = trades["net_pnl_inr"].cumsum()

    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    # Cumulative P&L
    axes[0].plot(trades["entry_time"], trades["cumulative_pnl"], marker="o", markersize=3)
    axes[0].axhline(0, color="red", linestyle="--", linewidth=0.8)
    axes[0].set_title("Cumulative Net P&L (₹)")
    axes[0].set_xlabel("Trade Entry Time")
    axes[0].set_ylabel("₹")
    axes[0].xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    fig.autofmt_xdate()

    # Per-trade P&L bar
    colors = ["green" if v > 0 else "red" for v in trades["net_pnl_inr"]]
    axes[1].bar(range(len(trades)), trades["net_pnl_inr"], color=colors)
    axes[1].axhline(0, color="black", linewidth=0.8)
    axes[1].set_title("Per-Trade Net P&L (₹)")
    axes[1].set_xlabel("Trade #")
    axes[1].set_ylabel("₹")

    plt.tight_layout()
    plt.savefig(os.path.join(out, "pnl_curve.png"), dpi=150)
    plt.close()


def plot_spread_distribution(spread_df: pd.DataFrame, symbol: str):
    out = _ensure_dir(symbol)
    fig, ax = plt.subplots(figsize=(10, 5))
    spread_df["spread_pct"].hist(bins=80, ax=ax, color="steelblue", edgecolor="none")
    ax.axvline(MIN_SPREAD_PCT, color="red", linestyle="--", label=f"Threshold {MIN_SPREAD_PCT}%")
    ax.set_title(f"{symbol} — Spread % Distribution")
    ax.set_xlabel("Spread (%)")
    ax.set_ylabel("Frequency")
    ax.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(out, "spread_distribution.png"), dpi=150)
    plt.close()


def generate_all(spread_df: pd.DataFrame, events: pd.DataFrame,
                 trades: pd.DataFrame, symbol: str):
    plot_spread_over_time(spread_df, events, symbol)
    plot_spread_distribution(spread_df, symbol)
    plot_pnl_curve(trades, symbol)
    print(f"  Charts saved → {REPORT_OUTPUT_DIR}/{symbol.replace('.', '_')}/")
